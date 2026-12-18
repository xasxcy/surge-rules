#!/usr/bin/env python3
"""Fetch upstream AI lists; publish exact mirrors and conservative service subsets."""
import json
import ipaddress
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    'dler': ('https://raw.githubusercontent.com/dler-io/Rules/main/Surge/Surge%203/Provider/AI%20Suite.list', 100),
    'extra': ('https://raw.githubusercontent.com/nexitallyy/ProxyRules/main/Extra_AI.list', 30),
    'sukka': ('https://ruleset.skk.moe/List/non_ip/ai.conf', 30),
    'sukka_ip': ('https://ruleset.skk.moe/List/ip/ai.conf', 100),
}
METACUBEX = {
    'claude': 'anthropic',
    'gemini': 'google-gemini',
    'openai': 'openai',
    'meta-ai': 'meta-ai',
}
for group, category in METACUBEX.items():
    SOURCES[f'metacubex-{group}'] = (
        f'https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/classical/{category}.list',
        5,
    )
TYPES = {'DOMAIN', 'DOMAIN-SUFFIX', 'DOMAIN-KEYWORD', 'URL-REGEX', 'PROCESS-NAME', 'IP-CIDR', 'IP-CIDR6', 'IP-ASN', 'USER-AGENT'}
# Only known service-owned names; shared auth/CDN hosts and IPs stay in original lists.
OWNED = {
    'claude': ('anthropic.com', 'claude.ai', 'claude.com', 'claudeusercontent.com', 'clau.de', 'claude.site'),
    'openai': ('openai.com', 'chatgpt.com', 'chat.com', 'oaistatic.com', 'oaistatsig.com', 'oaiusercontent.com', 'sora.com'),
    'gemini': ('gemini.google.com', 'generativelanguage.googleapis.com', 'aistudio.google.com', 'makersuite.google.com', 'antigravity-unleash.goog'),
}

def rules(text, allow_domain_regex=False):
    result = []
    for row in text.splitlines():
        line = row.strip()
        if not line or line.startswith(('#', ';', '//')):
            continue
        typ, sep, rest = line.partition(',')
        if allow_domain_regex and typ == 'DOMAIN-REGEX' and sep and rest:
            # Surge does not support this rule type; never reinterpret it as a keyword.
            continue
        if not sep or typ not in TYPES or not rest:
            raise ValueError('Unsupported upstream rule: ' + line[:150])
        result.append(line)
    return result


def reviewed_domain(rule, approved):
    """Accept only rules whose match scope is contained in an approved domain rule."""
    kind, value, *options = rule.split(',')
    if kind not in ('DOMAIN', 'DOMAIN-SUFFIX') or options:
        return False
    value = value.lower().rstrip('.')
    for entry in approved:
        approved_kind, approved_value, *_ = entry.split(',')
        approved_value = approved_value.lower().rstrip('.')
        if approved_kind == 'DOMAIN' and kind == 'DOMAIN' and value == approved_value:
            return True
        if approved_kind == 'DOMAIN-SUFFIX' and (
            value == approved_value or value.endswith('.' + approved_value)
        ):
            return True
    return False


def merged_rules(parsed):
    """Keep reviewed baseline rules and import only service-specific upstream additions."""
    static_sources = {
        'claude': ['vendor/blackmatrix7/rules/Claude.list', 'vendor/blackmatrix7/rules/Anthropic.list'],
        'gemini': ['vendor/blackmatrix7/rules/Gemini.list', 'vendor/blackmatrix7/rules/BardAI.list',
                   'rules/sukka-gemini-additions.list'],
        'openai': [],
        'meta-ai': [],
    }
    output, statistics = {}, {}
    for group in METACUBEX:
        approved = rules((ROOT / 'curated' / f'{group}.list').read_text())
        base = [rule for path in static_sources[group] for rule in rules((ROOT / path).read_text())]
        if group == 'openai':
            approved += [f'DOMAIN-SUFFIX,{name}' for name in OWNED['openai']]
        baseline = list(dict.fromkeys(base + approved))
        upstream = parsed[f'metacubex-{group}']
        selected = [r for r in upstream if reviewed_domain(r, baseline)]
        deferred = [r for r in upstream if r not in selected]
        # Existing general AI mirrors are kept in full for shared dependencies.
        selected += [r for name in ('dler', 'extra', 'sukka') for r in parsed[name]
                     if reviewed_domain(r, baseline)]
        merged = list(dict.fromkeys(baseline + selected))
        output[f'rules/{group}.list'] = (
            '# Generated from reviewed service rules, archived Blackmatrix7 where applicable, '
            'and approved upstream domains. See README and curated/.\n' + '\n'.join(merged) + '\n'
        )
        statistics[group] = {'rules': len(merged), 'metacubex_deferred': len(deferred)}
        for entry in deferred:
            print(f'{group}: not imported from MetaCubeX: {entry}')
    output['rules/claude-ip.list'] = (
        '# Anthropic ASN, verified against ARIN AS399358; no unsolicited DNS resolution.\n'
        'IP-ASN,399358,no-resolve\n'
    )
    return output, statistics

def service(line):
    typ, _, value = line.partition(',')
    if typ not in {'DOMAIN', 'DOMAIN-SUFFIX'}:
        return None
    value = value.split(',', 1)[0].lower().rstrip('.')
    matches = [name for name, domains in OWNED.items() if any(value == d or value.endswith('.' + d) for d in domains)]
    return matches[0] if len(matches) == 1 else None

def main():
    texts, parsed = {}, {}
    for name, (url, minimum) in SOURCES.items():
        req = urllib.request.Request(url, headers={'User-Agent': 'surge-ai-rules-updater/1.0'})
        with urllib.request.urlopen(req, timeout=45) as response:
            data = response.read(4_000_001)
        if len(data) > 4_000_000:
            raise ValueError(f'{name}: unexpectedly large')
        texts[name] = data.decode('utf-8-sig')
        parsed[name] = rules(texts[name], allow_domain_regex=name.startswith('metacubex-'))
        if len(parsed[name]) < minimum:
            raise ValueError(f'{name}: too few rules ({len(parsed[name])})')
    # Only publish voice IPs present in both Sukka and OpenAI's current feed.
    req = urllib.request.Request('https://openai.com/chatgpt-voice.json', headers={'User-Agent': 'surge-rules-updater/1.0'})
    with urllib.request.urlopen(req, timeout=45) as response:
        official = json.load(response)
    networks = set()
    for item in official['prefixes']:
        for key in ('ipv4Prefix', 'ipv6Prefix'):
            if key in item:
                networks.add(ipaddress.ip_network(item[key], strict=True))
    if len(networks) < 100:
        raise ValueError('OpenAI voice feed unexpectedly short')
    voice = []
    for line in parsed['sukka_ip']:
        fields = line.split(',')
        if fields[0] == 'IP-ASN':
            continue  # ASN ownership is broader than OpenAI's explicit voice addresses.
        if fields[0] not in ('IP-CIDR', 'IP-CIDR6') or fields[2:] != ['no-resolve']:
            raise ValueError('Unexpected Sukka AI IP rule: ' + line)
        if ipaddress.ip_network(fields[1], strict=True) in networks:
            voice.append(line)
    voice = list(dict.fromkeys(voice))
    if len(voice) < 100:
        raise ValueError('Sukka / OpenAI voice IP intersection unexpectedly short')
    output, service_statistics = merged_rules(parsed)
    output['rules/openai-voice-ip.list'] = '# Sukka AI IP rules confirmed by OpenAI official voice feed; AGPL-3.0; see README.\n' + '\n'.join(voice) + '\n'
    # Exact ordered rule lines preserve the original source's semantics and options.
    for name in ('dler', 'extra'):
        output[f'rules/{name}.list'] = '\n'.join(parsed[name]) + '\n'
    for name in OWNED:
        selected = [r for r in parsed['dler'] if service(r) == name]
        if not selected:
            raise ValueError(f'dler: empty {name} service subset')
        output[f'rules/dler-{name}.list'] = '\n'.join(selected) + ('\n' if selected else '')
    report = {n: len(p) for n, p in parsed.items()}
    report['openai_official_voice_prefixes'] = len(networks)
    report['confirmed_voice_ip_rules'] = len(voice)
    report['merged_services'] = service_statistics
    report['unsupported_metacubex_domain_regex'] = {
        name: sum(line.strip().startswith('DOMAIN-REGEX,') for line in texts[name].splitlines())
        for name in SOURCES if name.startswith('metacubex-')
    }
    for name, count in report['unsupported_metacubex_domain_regex'].items():
        if count:
            print(f'{name}: skipped {count} unsupported DOMAIN-REGEX rule(s)')
    report['dler_services'] = {n: sum(service(r) == n for r in parsed['dler']) for n in OWNED}
    report['sukka_rules_not_exactly_in_existing_ai'] = len(set(parsed['sukka']) - set(parsed['dler']) - set(parsed['extra']))
    output['report.json'] = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n'
    # Nothing is written until every fetch and validation succeeds.
    for name, content in output.items():
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'Update failed: {e}', file=sys.stderr)
        sys.exit(1)
