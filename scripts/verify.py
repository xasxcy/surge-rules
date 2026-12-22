#!/usr/bin/env python3
"""Check generated service coverage and guard against unsafe scope expansion."""
import ipaddress
import json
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

    assert 'modules' in report and set(report['modules'].keys()) >= {
        'kokoryh_bilibili_keep_tabs',
        'ddgksf_keep_keep_tabs',
        'ddgksf_adblock_keep_tabs',
    }, 'report.json missing modules metadata'
    print('Generated service rule and module checks passed.')
