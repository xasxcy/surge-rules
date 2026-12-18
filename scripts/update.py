#!/usr/bin/env python3
"""Fetch upstream AI lists; publish exact mirrors and conservative service subsets."""
import json
import ipaddress
import re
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
TYPES = {'DOMAIN', 'DOMAIN-SUFFIX', 'DOMAIN-KEYWORD', 'URL-REGEX', 'PROCESS-NAME', 'IP-CIDR', 'IP-CIDR6', 'IP-ASN', 'USER-AGENT'}
# Only known service-owned names; shared auth/CDN hosts and IPs stay in original lists.
OWNED = {
    'claude': ('anthropic.com', 'claude.ai', 'claude.com', 'claudeusercontent.com', 'clau.de', 'claude.site'),
    'openai': ('openai.com', 'chatgpt.com', 'chat.com', 'oaistatic.com', 'oaistatsig.com', 'oaiusercontent.com', 'sora.com'),
    'gemini': ('gemini.google.com', 'generativelanguage.googleapis.com', 'aistudio.google.com', 'makersuite.google.com', 'antigravity-unleash.goog'),
}

def rules(text):
    result = []
    for row in text.splitlines():
        line = row.strip()
        if not line or line.startswith(('#', ';', '//')):
            continue
        typ, sep, rest = line.partition(',')
        if not sep or typ not in TYPES or not rest:
            raise ValueError('Unsupported upstream rule: ' + line[:150])
        result.append(line)
    return result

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
        parsed[name] = rules(texts[name])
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
    output = {}
    output['rules/openai-voice-ip.list'] = '# Sukka AI IP rules confirmed by OpenAI official voice feed; AGPL-3.0; see README.\n' + '\n'.join(voice) + '\n'
    # Exact ordered rule lines preserve the original source's semantics and options.
    for name in ('dler', 'extra'):
        output[f'rules/{name}.list'] = '\n'.join(parsed[name]) + '\n'
    for name in OWNED:
        selected = [r for r in parsed['dler'] if service(r) == name]
        if not selected:
            raise ValueError(f'dler: empty {name} service subset')
        output[f'rules/dler-{name}.list'] = '\n'.join(selected) + ('\n' if selected else '')
        candidate = list(dict.fromkeys(r for src in ('sukka', 'extra') for r in parsed[src] if service(r) == name))
        output[f'candidates/{name}.list'] = '# Sources: SukkaW/Surge (AGPL-3.0) and nexitallyy/ProxyRules; see README\n' + '\n'.join(candidate) + ('\n' if candidate else '')
    # Dler labels sections by service; these unreviewed groups retain shared dependencies
    # and IPs. They are candidates only, not used to change profile policies.
    section = None
    groups = {}
    for line in texts['dler'].splitlines():
        if line.startswith('# > '):
            title = line[4:].strip()
            slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
            if not slug or slug in groups:
                raise ValueError(f'dler: duplicate or invalid section {title}')
            groups[slug] = []
            section = slug
        elif line.strip() and not line.lstrip().startswith(('#', ';', '//')):
            if section is None:
                raise ValueError('dler: rule without section')
            groups[section].extend(rules(line))
    for slug, entries in groups.items():
        output[f'candidates/dler-sections/{slug}.list'] = '# Unreviewed Dler section; may include shared domains or IPs.\n' + '\n'.join(entries) + '\n'
    output['candidates/sukka-ai.list'] = '# Source: https://github.com/SukkaW/Surge (AGPL-3.0)\n' + '\n'.join(parsed['sukka']) + '\n'
    output['candidates/sukka-ai-ip.list'] = '# Source: https://github.com/SukkaW/Surge (AGPL-3.0)\n' + '\n'.join(parsed['sukka_ip']) + '\n'
    report = {n: len(p) for n, p in parsed.items()}
    report['openai_official_voice_prefixes'] = len(networks)
    report['confirmed_voice_ip_rules'] = len(voice)
    report['dler_services'] = {n: sum(service(r) == n for r in parsed['dler']) for n in OWNED}
    report['sukka_rules_not_exactly_in_existing_ai'] = len(set(parsed['sukka']) - set(parsed['dler']) - set(parsed['extra']))
    output['report.json'] = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n'
    # Nothing is written until every fetch and validation succeeds.
    for name, content in output.items():
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    section_dir = ROOT / 'candidates/dler-sections'
    for old in section_dir.glob('*.list'):
        if str(old.relative_to(ROOT)) not in output:
            old.unlink()
    print(json.dumps(report, ensure_ascii=False))

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'Update failed: {e}', file=sys.stderr)
        sys.exit(1)
