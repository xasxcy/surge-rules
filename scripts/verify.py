#!/usr/bin/env python3
"""Check generated service coverage and guard against unsafe scope expansion."""
import ipaddress
import json
import shutil
import subprocess
from update import (
    ROOT,
    rules,
    reviewed_domain,
    is_redundant_domain_rule,
    compress_domain_rules,
    filter_confirmed_voice_ips,
)


def load(path):
    return rules((ROOT / path).read_text())


def is_covered(rule, generated):
    """Check whether a source rule is preserved verbatim or semantically covered by generated rules."""
    if rule in generated:
        return True
    kind, *rest = rule.split(',')
    if kind in ('DOMAIN', 'DOMAIN-SUFFIX') and len(rest) == 1:
        return reviewed_domain(rule, generated)
    return False


if __name__ == '__main__':
    groups = {name: load(f'rules/{name}.list') for name in ('claude', 'gemini', 'openai', 'meta-ai')}
    for name, entries in groups.items():
        assert len(entries) == len(set(entries)), f'{name}: duplicate rules'
        suffixes = {
            e.split(',')[1].lower().rstrip('.')
            for e in entries
            if e.startswith('DOMAIN-SUFFIX,') and len(e.split(',')) == 2
        }
        redundant = [e for e in entries if is_redundant_domain_rule(e, suffixes)]
        assert not redundant, f'{name}: internal DOMAIN/DOMAIN-SUFFIX redundancy: {redundant}'
        approved = load(f'curated/{name}.list')
        missing = [r for r in approved if not is_covered(r, entries)]
        assert not missing, f'{name}: uncovered curated rules: {missing}'
        assert all(not entry.startswith(('IP-', 'DOMAIN-REGEX,')) for entry in entries), name

    # Cross-service exact domain / suffix overlap check
    names = list(groups.keys())
    for i, left in enumerate(names):
        for right in names[i + 1:]:
            for entry in groups[left]:
                if entry.startswith(('DOMAIN,', 'DOMAIN-SUFFIX,')) and len(entry.split(',')) == 2:
                    assert not reviewed_domain(entry, groups[right]), f'overlap {left}->{right}: {entry}'
            for entry in groups[right]:
                if entry.startswith(('DOMAIN,', 'DOMAIN-SUFFIX,')) and len(entry.split(',')) == 2:
                    assert not reviewed_domain(entry, groups[left]), f'overlap {right}->{left}: {entry}'

    for name, files in {
        'claude': ('Claude', 'Anthropic'),
        'gemini': ('Gemini', 'BardAI'),
    }.items():
        for filename in files:
            missing = [r for r in load(f'vendor/blackmatrix7/rules/{filename}.list') if not is_covered(r, groups[name])]
            assert not missing, f'{filename}: uncovered vendor rules: {missing}'
    missing_sukka = [r for r in load('rules/sukka-gemini-additions.list') if not is_covered(r, groups['gemini'])]
    assert not missing_sukka, f'sukka-gemini-additions: uncovered rules: {missing_sukka}'

    for group, hosts in {
        'claude': (
            'bridge.claudeusercontent.com',
            'widget.claudemcpcontent.com',
            'servd-anthropic-website.b-cdn.net',
            'o1158394.ingest.us.sentry.io',
            'claude.dev',
            'claude.new',
            'claudestudio.com',
            'claudeacademy.com',
            'anthropic.team',
        ),
        'gemini': (
            'aicode.googleapis.com',
            'businessaicode.googleapis.com',
            'notebooklm.google.com',
            'daily-cloudcode-pa.sandbox.googleapis.com',
            'notebooklm.cloud.google.com',
            'jules.googleapis.com',
            'opal.withgoogle.com',
        ),
        'openai': ('chatgpt.com', 'backend-v2.crixet.com', 'example.chatgpt.site'),
        'meta-ai': ('metaaiusercontent.com', 'metaaivm.com', 'vibes.ai'),
    }.items():
        for host in hosts:
            assert reviewed_domain(f'DOMAIN,{host}', groups[group]), (group, host)

    for host in ('stripe.com', 'sentry.io', 'auth0.com', 'googleapis.com', 'cloudflare.com', 'aiplatform.googleapis.com'):
        assert not any(reviewed_domain(f'DOMAIN,{host}', entries) for entries in groups.values()), host

    assert not reviewed_domain('DOMAIN-SUFFIX,aicode.googleapis.com', groups['gemini'])
    assert reviewed_domain('DOMAIN,bridge.claudeusercontent.com', groups['claude'])
    assert not reviewed_domain('DOMAIN-SUFFIX,example.com', ['DOMAIN,example.com'])
    assert not reviewed_domain('DOMAIN,notexample.com', ['DOMAIN-SUFFIX,example.com'])

    # Unit tests for compress_domain_rules: case/trailing-dot dedup, suffix compression, DOMAIN-KEYWORD preservation
    assert compress_domain_rules([
        'DOMAIN-SUFFIX,Example.COM.',
        'DOMAIN-SUFFIX,example.com',
        'DOMAIN,Sub.Example.com.',
        'DOMAIN-SUFFIX,sub.example.com',
        'DOMAIN-KEYWORD,example',
        'DOMAIN,Other.Test.',
        'DOMAIN,other.test',
    ]) == [
        'DOMAIN-SUFFIX,Example.COM.',
        'DOMAIN-KEYWORD,example',
        'DOMAIN,Other.Test.',
    ]
    assert compress_domain_rules([
        'DOMAIN-KEYWORD,generativelanguage',
        'DOMAIN-SUFFIX,generativelanguage.googleapis.com',
        'DOMAIN,generativelanguage.example.com',
    ]) == [
        'DOMAIN-KEYWORD,generativelanguage',
        'DOMAIN-SUFFIX,generativelanguage.googleapis.com',
        'DOMAIN,generativelanguage.example.com',
    ]

    # Unit tests for filter_confirmed_voice_ips: collapsed /31 accepted iff both /32s confirmed; partial /31 supernet rejected
    pair_nets = {
        ipaddress.ip_network('134.138.50.120/32', strict=True),
        ipaddress.ip_network('134.138.50.121/32', strict=True),
    }
    matched_pair, collapsed_pair = filter_confirmed_voice_ips(
        ['IP-CIDR,134.138.50.120/31,no-resolve', 'IP-ASN,399358,no-resolve'],
        pair_nets,
    )
    assert matched_pair == ['IP-CIDR,134.138.50.120/31,no-resolve'] and collapsed_pair == 1

    single_net = {ipaddress.ip_network('134.138.50.120/32', strict=True)}
    matched_single, collapsed_single = filter_confirmed_voice_ips(
        ['IP-CIDR,134.138.50.120/31,no-resolve', 'IP-CIDR,134.138.50.120/32,no-resolve'],
        single_net,
    )
    assert matched_single == ['IP-CIDR,134.138.50.120/32,no-resolve'] and collapsed_single == 1

    for mirror in ('rules/dler.list', 'rules/extra.list', 'rules/extra-no-process.list'):
        mirror_rules = load(mirror)
        assert len(mirror_rules) > 0, f'{mirror}: empty'
    extra_all = load('rules/extra.list')
    extra_no_proc = load('rules/extra-no-process.list')
    assert not any(r.startswith('PROCESS-NAME,') for r in extra_no_proc), 'extra-no-process.list: contains PROCESS-NAME'
    assert extra_no_proc == [r for r in extra_all if not r.startswith('PROCESS-NAME,')], 'extra-no-process.list: mismatch with extra.list'

    assert load('rules/claude-ip.list') == ['IP-ASN,399358,no-resolve']

    httpdns_curated = load('curated/httpdns.list')
    httpdns_rules = load('rules/httpdns.list')
    assert len(httpdns_rules) >= 20, f'httpdns.list: unexpectedly short ({len(httpdns_rules)})'
    assert httpdns_rules == httpdns_curated, 'rules/httpdns.list: mismatch with curated/httpdns.list'
    assert all(r.startswith('DOMAIN,') and len(r.split(',')) == 2 for r in httpdns_rules), 'rules/httpdns.list: must contain exact DOMAIN rules only'
    assert 'DOMAIN,httpdns.n.netease.com' not in httpdns_rules, 'rules/httpdns.list: must not override NetEase Direct exception'

    voice_ips = load('rules/openai-voice-ip.list')
    assert len(voice_ips) >= 100, f'openai-voice-ip.list: unexpectedly short ({len(voice_ips)})'
    assert len(voice_ips) == len(set(voice_ips)), 'openai-voice-ip.list: duplicate rules'
    for line in voice_ips:
        fields = line.split(',')
        assert fields[0] in ('IP-CIDR', 'IP-CIDR6') and fields[2:] == ['no-resolve'], f'unexpected voice IP rule: {line}'
        ipaddress.ip_network(fields[1], strict=True)

    report = json.loads((ROOT / 'report.json').read_text(encoding='utf-8'))
    assert report['confirmed_voice_ip_rules'] == len(voice_ips), (
        report['confirmed_voice_ip_rules'],
        len(voice_ips),
    )
    assert report['extra_no_process'] == len(extra_no_proc), (
        report['extra_no_process'],
        len(extra_no_proc),
    )
    assert report['httpdns_curated_rules'] == len(httpdns_rules), (
        report['httpdns_curated_rules'],
        len(httpdns_rules),
    )

    # Verify auto-generated tab-preserving Surge modules
    kokoryh_mod = (ROOT / 'modules/kokoryh-bilibili-keep-tabs.sgmodule').read_text(encoding='utf-8')
    assert kokoryh_mod.startswith('#!name='), 'kokoryh module must start with #!name='
    for line in kokoryh_mod.splitlines():
        if line.strip().startswith('#'):
            continue
        for bad in (r'show\/tab\/v2', r'patch\/tab', r'account\/(?:mine', r'mine(?:\/ipad)'):
            assert bad not in line, f'kokoryh module active line still contains {bad}: {line}'
    assert 'bilibili.json = type=http-response' in kokoryh_mod
    assert 'bilibili.protobuf = type=http-response' in kokoryh_mod
    for required in (
        'manga\\.bilibili\\.com',
        'cm\\.bilibili\\.com',
        'adtrack\\.qianwen\\.com',
        'tkio-redirect\\.solar-engine\\.com',
        'api\\.vc\\.bilibili\\.com',
    ):
        assert required in kokoryh_mod, f'kokoryh module missing merged BiliUniverse block: {required}'

    for keep_mod_name, min_lines in (
        ('modules/ddgksf-keep-keep-tabs.sgmodule', 20),
        ('modules/ddgksf-adblock-keep-tabs.sgmodule', 400),
    ):
        mod_text = (ROOT / keep_mod_name).read_text(encoding='utf-8')
        assert mod_text.startswith('#!name='), f'{keep_mod_name} must start with #!name='
        active_lines = [l.strip() for l in mod_text.splitlines() if l.strip() and not l.strip().startswith('#')]
        assert len(active_lines) >= min_lines, f'{keep_mod_name}: unexpectedly short ({len(active_lines)})'
        for line in active_lines:
            assert 'config\\/v\\d\\/basic' not in line and 'config/v' not in line, (
                f'{keep_mod_name}: Keep bottom-bar/tab purge survived: {line}'
            )
            assert 'reject-tinygif' not in line, f'{keep_mod_name}: invalid Surge URL rewrite action reject-tinygif'
        assert any('people\\/my$' in l for l in active_lines), f'{keep_mod_name}: missing Keep people/my adblock'
        assert any('twins\\/v4\\/feed\\/course' in l for l in active_lines), f'{keep_mod_name}: missing Keep feed adblock'

    # Universal checks across all generated Surge modules
    all_modules = sorted((ROOT / 'modules').glob('*.sgmodule'))
    assert len(all_modules) >= 11, f'expected >= 11 modules, found {len(all_modules)}'
    has_jq = shutil.which('jq') is not None
    for mod_path in all_modules:
        mod_text = mod_path.read_text(encoding='utf-8')
        assert mod_text.startswith('#!name='), f'{mod_path.name}: must start with #!name='
        in_script = False
        script_names = []
        jq_patterns = []
        for raw_ln in mod_text.splitlines():
            ln = raw_ln.strip()
            if not ln or ln.startswith('#'):
                continue
            if ln.startswith('[') and ln.endswith(']'):
                in_script = ln.lower() == '[script]'
                continue
            assert 'reject-tinygif' not in ln, f'{mod_path.name}: invalid reject-tinygif action'
            if ln.startswith('http-response-jq '):
                assert '= "[]"' not in ln and '= "{}"' not in ln, f'{mod_path.name}: buggy stringified jq literal: {ln}'
                parts = ln.split(' ', 2)
                assert len(parts) == 3, f'{mod_path.name}: malformed http-response-jq line: {ln}'
                jq_patterns.append(parts[1])
                jq_expr = parts[2].strip()
                if len(jq_expr) >= 2 and jq_expr[0] == "'" and jq_expr[-1] == "'":
                    jq_expr = jq_expr[1:-1]
                if has_jq:
                    # Compile-check jq expression without failing on dummy-input runtime null dereference
                    res = subprocess.run(
                        ['jq', '-n', f'empty | ({jq_expr})'],
                        text=True,
                        capture_output=True,
                    )
                    assert res.returncode == 0, f'{mod_path.name}: jq compile error for {parts[1]}: {res.stderr.strip()}'
            if in_script and '=' in ln:
                script_names.append(ln.split('=', 1)[0].strip())
        assert len(script_names) == len(set(script_names)), f'{mod_path.name}: duplicate [Script] names detected'
        assert len(jq_patterns) == len(set(jq_patterns)), f'{mod_path.name}: duplicate http-response-jq URL patterns detected'

    # Verify standalone StartUpAds module
    startup_mod = (ROOT / 'modules/ddgksf-startup-ads.sgmodule').read_text(encoding='utf-8')
    startup_active = [l.strip() for l in startup_mod.splitlines() if l.strip() and not l.strip().startswith('#')]
    assert len(startup_active) >= 350, f'ddgksf-startup-ads: unexpectedly short ({len(startup_active)})'

    # Verify NetEase Cloud Music module (tab-preserving + binary-body-mode=1)
    netease_mod = (ROOT / 'modules/netease-adblock-keep-tabs.sgmodule').read_text(encoding='utf-8')
    netease_active = [l.strip() for l in netease_mod.splitlines() if l.strip() and not l.strip().startswith('#')]
    assert not any('framework\\/tab' in l or 'framework/tab' in l for l in netease_active), (
        'netease module: bottom tab purge survived'
    )
    netease_scripts = [l for l in netease_active if 'netease.adblock.js' in l]
    assert len(netease_scripts) >= 20, f'netease module: expected >= 20 scripts, got {len(netease_scripts)}'
    assert all('binary-body-mode=1' in l for l in netease_scripts), (
        'netease module: every EAPI script must set binary-body-mode=1'
    )

    # Verify Kelee Amap module (pure native jq, zero JS)
    kelee_amap_mod = (ROOT / 'modules/kelee-amap-adblock.sgmodule').read_text(encoding='utf-8')
    assert '[Script]' not in kelee_amap_mod, 'kelee-amap module should be pure jq/Map Local with zero JS'
    assert '."920bestwishes"' in kelee_amap_mod, 'kelee-amap: numeric jq key 920bestwishes must be quoted'
    assert 'trim_detail' in kelee_amap_mod, 'kelee-amap: missing inlined search_poi_detail.jq'
    assert 'strip_group_banner' in kelee_amap_mod, 'kelee-amap: missing inlined updatable.jq'

    # Verify Kelee Zhihu module (pure native jq, zero JS, HTTPDNS/QUIC strip)
    kelee_zhihu_mod = (ROOT / 'modules/kelee-zhihu-adblock.sgmodule').read_text(encoding='utf-8')
    assert '[Script]' not in kelee_zhihu_mod, 'kelee-zhihu module should be pure jq/Map Local with zero JS'
    assert 'sugarQuicConfig' in kelee_zhihu_mod, 'kelee-zhihu: missing HTTPDNS/QUIC config strip'

    # Verify Kelee Weibo domestic module
    kelee_weibo_mod = (ROOT / 'modules/kelee-weibo-adblock.sgmodule').read_text(encoding='utf-8')
    assert 'DOMAIN-SUFFIX,biz.weibo.com,REJECT' in kelee_weibo_mod
    kelee_weibo_scripts = [l for l in kelee_weibo_mod.splitlines() if 'Weibo_remove_ads.js' in l and not l.strip().startswith('#')]
    assert len(kelee_weibo_scripts) >= 18, f'kelee-weibo: expected >= 18 scripts, got {len(kelee_weibo_scripts)}'

    # Verify Kelee Caiyun module
    kelee_caiyun_mod = (ROOT / 'modules/kelee-caiyun-adblock.sgmodule').read_text(encoding='utf-8')
    assert 'DOMAIN,ad.cyapi.cn,REJECT' in kelee_caiyun_mod
    assert 'wrapper.cyapi.cn' in kelee_caiyun_mod.split('[MITM]', 1)[1], 'kelee-caiyun: wrapper.cyapi.cn missing from [MITM]'

    # Verify ddgksf Weibo International split module
    weibo_intl_mod = (ROOT / 'modules/ddgksf-weibo-intl-adblock.sgmodule').read_text(encoding='utf-8')
    assert 'DOMAIN-SUFFIX,api.touch-moblie.com,REJECT' in weibo_intl_mod
    assert 'weibointl.api.weibo.cn' in weibo_intl_mod
    assert 'statuses/container_detail' not in weibo_intl_mod, 'weibo-intl module should not include domestic Weibo rules'

    # Verify Xiaohongshu combined module & merged JS
    xhs_mod = (ROOT / 'modules/xhs-adblock-feed-time.sgmodule').read_text(encoding='utf-8')
    assert '#!arguments=show_feed_time:false' in xhs_mod, 'xhs module must default show_feed_time to false'
    assert 'argument="feedTime={{{show_feed_time}}}"' in xhs_mod, 'xhs homefeed script must wire show_feed_time argument'
    assert 'AND,((PROTOCOL,QUIC),(DOMAIN-SUFFIX,xiaohongshu.com)),REJECT' in xhs_mod
    assert "http-response-jq ^https:\\/\\/edith\\.xiaohongshu\\.com\\/api\\/sns\\/v1\\/search\\/banner_list$ '.data = {}'" in xhs_mod
    assert "http-response-jq ^https:\\/\\/edith\\.xiaohongshu\\.com\\/api\\/sns\\/v4\\/search\\/trending\\? '.data.queries = [] | .data.hint_word = {}'" in xhs_mod
    assert 'v\\d+\\/homefeed\\?' in xhs_mod
    xhs_scripts = [l for l in xhs_mod.splitlines() if 'xhs-adblock-feed-time.js' in l and not l.strip().startswith('#')]
    assert len(xhs_scripts) == 12, f'xhs module: expected 12 scripts, got {len(xhs_scripts)}'

    xhs_js_path = ROOT / 'modules/scripts/xhs-adblock-feed-time.js'
    assert xhs_js_path.exists(), 'missing modules/scripts/xhs-adblock-feed-time.js'
    if shutil.which('node'):
        subprocess.run(['node', '--check', str(xhs_js_path)], check=True)
        node_test = r"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync(process.argv[1], 'utf8');
function runCase(url, bodyObj, arg) {
  let result = null;
  const ctx = {
    $request: { url },
    $response: { body: JSON.stringify(bodyObj) },
    $persistentStore: { read: () => null, write: () => true },
    $done: (out) => { if (result === null) result = out; },
    console, Date, JSON, Map, Object, Array, RegExp, String, Number, parseInt, isNaN,
  };
  if (arg !== undefined) ctx.$argument = arg;
  vm.runInNewContext(code, ctx);
  return result;
}
const sampleFeed = {
  data: [
    { model_type: 'note', id: '65f000000000000000000001', ads_info: { ad: 1 }, display_title: 'Ad Post' },
    { model_type: 'note', id: '65f000000000000000000002', display_title: 'Hello XHS' },
    { model_type: 'note', id: '65f000000000000000000003', display_title: '(2024-03-12) Already Prefixed' },
  ],
};
// 1. Default OFF (feedTime=false and omitted $argument): ad removed, title NOT prefixed
for (const offArg of ['feedTime=false', 'feedTime=0', undefined]) {
  const rOff = runCase('https://edith.xiaohongshu.com/api/sns/v6/homefeed?foo=1', sampleFeed, offArg);
  const outOff = JSON.parse(rOff.body);
  if (outOff.data.length !== 2) throw new Error('expected 2 items when OFF, got ' + outOff.data.length);
  if (outOff.data[0].display_title !== 'Hello XHS') {
    throw new Error('title should NOT be prefixed when OFF: ' + outOff.data[0].display_title);
  }
}
// 2. Enabled ON (feedTime=true / feedTime=1): ad removed + note gets timestamp prefix + idempotent
for (const onArg of ['feedTime=true', 'feedTime=1']) {
  const rOn = runCase('https://edith.xiaohongshu.com/api/sns/v6/homefeed?foo=1', sampleFeed, onArg);
  const outOn = JSON.parse(rOn.body);
  if (outOn.data.length !== 2) throw new Error('expected 2 items after ad filter, got ' + outOn.data.length);
  if (!/^\(\d{4}-\d{2}-\d{2}\) Hello XHS$/.test(outOn.data[0].display_title)) {
    throw new Error('unexpected title when ON: ' + outOn.data[0].display_title);
  }
  if (outOn.data[1].display_title !== '(2024-03-12) Already Prefixed') {
    throw new Error('prefix not idempotent: ' + outOn.data[1].display_title);
  }
}
// 3. future v7/homefeed fallback respects toggle
const r2Off = runCase('https://rec.xiaohongshu.com/api/sns/v7/homefeed?x=1', {
  data: [{ model_type: 'note', id: '65f000000000000000000002', title: 'Future V7' }],
}, 'feedTime=false');
if (Object.keys(r2Off).length !== 0) throw new Error('v7 fallback should pass through when OFF');
const r2On = runCase('https://rec.xiaohongshu.com/api/sns/v7/homefeed?x=1', {
  data: [{ model_type: 'note', id: '65f000000000000000000002', title: 'Future V7' }],
}, 'feedTime=true');
const out2On = JSON.parse(r2On.body);
if (!/^\(\d{4}-\d{2}-\d{2}\) Future V7$/.test(out2On.data[0].title)) {
  throw new Error('v7 fallback failed when ON: ' + out2On.data[0].title);
}
// 4. unmatched URL passes through untouched
const r3 = runCase('https://edith.xiaohongshu.com/api/sns/v1/other', { ok: true }, 'feedTime=true');
if (Object.keys(r3).length !== 0) throw new Error('expected empty $done({}) for unmatched URL');
"""
        subprocess.run(['node', '-e', node_test, str(xhs_js_path)], check=True)

    assert 'modules' in report and set(report['modules'].keys()) >= {
        'kokoryh_bilibili_keep_tabs',
        'ddgksf_keep_keep_tabs',
        'ddgksf_adblock_keep_tabs',
        'ddgksf_startup_ads',
        'netease_adblock_keep_tabs',
        'xhs_adblock_feed_time',
        'kelee_amap_adblock',
        'kelee_zhihu_adblock',
        'kelee_weibo_adblock',
        'kelee_caiyun_adblock',
        'ddgksf_weibo_intl_adblock',
    }, 'report.json missing modules metadata'

    sr_allowed = {'DOMAIN', 'DOMAIN-SUFFIX', 'DOMAIN-KEYWORD', 'IP-CIDR', 'IP-CIDR6', 'IP-ASN', 'USER-AGENT'}
    sr_expected = {
        'sukka-reject-nonip': 200,
        'sukka-reject-no-drop': 20,
        'sukka-reject-drop': 15,
        'sukka-domestic': 500,
        'sukka-apple-services': 10,
        'sukka-sogouinput': 5,
        'sukka-ai-nonip': 30,
        'google': 500,
    }
    assert 'shadowrocket' in report and set(report['shadowrocket'].keys()) >= set(sr_expected.keys()), (
        'report.json missing shadowrocket metadata'
    )
    for sr_name, sr_min in sr_expected.items():
        sr_path = ROOT / 'shadowrocket' / 'rules' / f'{sr_name}.list'
        assert sr_path.exists(), f'missing shadowrocket rule file: {sr_path}'
        sr_lines = [
            line.strip()
            for line in sr_path.read_text(encoding='utf-8').splitlines()
            if line.strip() and not line.strip().startswith('#')
        ]
        assert len(sr_lines) >= sr_min, f'{sr_name}: too few rules ({len(sr_lines)} < {sr_min})'
        assert len(sr_lines) == len(set(sr_lines)), f'{sr_name}: duplicate rules'
        for sr_line in sr_lines:
            sr_typ = sr_line.split(',', 1)[0]
            assert sr_typ in sr_allowed, f'{sr_name}: unsupported Shadowrocket rule type {sr_typ!r} in {sr_line}'
            assert ' //' not in sr_line, f'{sr_name}: inline // comment not allowed in {sr_line}'
    print('Generated service rule, module, and Shadowrocket checks passed.')
