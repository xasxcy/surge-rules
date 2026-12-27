#!/usr/bin/env python3
"""Generate Shadowrocket-compatible rule-set mirrors by stripping Surge-only rule types."""
import json
import sys
from pathlib import Path

from update import ROOT, atomic_write_text, fetch_bytes

SR_SUPPORTED_TYPES = {
    'DOMAIN',
    'DOMAIN-SUFFIX',
    'DOMAIN-KEYWORD',
    'IP-CIDR',
    'IP-CIDR6',
    'IP-ASN',
    'USER-AGENT',
}

SR_SKIPPED_TYPES = {
    'DOMAIN-WILDCARD',
    'DOMAIN-REGEX',
    'PROCESS-NAME',
    'URL-REGEX',
    'AND',
    'OR',
    'NOT',
    'DEST-PORT',
    'PROTOCOL',
}

REMOTE_SOURCES = {
    'sukka-reject-nonip': (
        'https://ruleset.skk.moe/List/non_ip/reject.conf',
        200,
        'Sukka non_ip/reject.conf (AGPL-3.0)',
    ),
    'sukka-reject-no-drop': (
        'https://ruleset.skk.moe/List/non_ip/reject-no-drop.conf',
        20,
        'Sukka non_ip/reject-no-drop.conf (AGPL-3.0)',
    ),
    'sukka-reject-drop': (
        'https://ruleset.skk.moe/List/non_ip/reject-drop.conf',
        15,
        'Sukka non_ip/reject-drop.conf (AGPL-3.0)',
    ),
    'sukka-domestic': (
        'https://ruleset.skk.moe/List/non_ip/domestic.conf',
        500,
        'Sukka non_ip/domestic.conf (AGPL-3.0)',
    ),
    'sukka-apple-services': (
        'https://ruleset.skk.moe/List/non_ip/apple_services.conf',
        10,
        'Sukka non_ip/apple_services.conf (AGPL-3.0)',
    ),
    'sukka-sogouinput': (
        'https://ruleset.skk.moe/List/non_ip/sogouinput.conf',
        5,
        'Sukka non_ip/sogouinput.conf (AGPL-3.0)',
    ),
    'sukka-ai-nonip': (
        'https://ruleset.skk.moe/List/non_ip/ai.conf',
        30,
        'Sukka non_ip/ai.conf (AGPL-3.0)',
    ),
}

LOCAL_SOURCES = {
    'google': (
        'vendor/blackmatrix7/rules/Google.list',
        500,
        'Archived Blackmatrix7 Google.list (GPL-2.0-or-later)',
    ),
}


def filter_shadowrocket_rules(text, source_name):
    """Keep only Shadowrocket-supported rule lines; fail closed on unknown types."""
    kept = []
    seen = set()
    skipped = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(('#', ';', '//')):
            continue
        typ, sep, rest = line.partition(',')
        if not sep or not rest:
            raise ValueError(f'{source_name}: malformed rule line: {line[:150]}')
        if typ in SR_SKIPPED_TYPES:
            skipped[typ] = skipped.get(typ, 0) + 1
            continue
        if typ not in SR_SUPPORTED_TYPES:
            raise ValueError(f'{source_name}: unknown rule type {typ!r} in: {line[:150]}')
        # Strip inline // comments if any upstream embeds them
        if ' //' in line:
            line = line.split(' //', 1)[0].strip()
        if line not in seen:
            seen.add(line)
            kept.append(line)
    return kept, skipped


def main():
    outputs = {}
    stats = {}
    headers = {'User-Agent': 'surge-rules-shadowrocket-updater/1.0'}

    for name, (url, minimum, attribution) in REMOTE_SOURCES.items():
        text = fetch_bytes(url, headers=headers).decode('utf-8-sig')
        kept, skipped = filter_shadowrocket_rules(text, name)
        if len(kept) < minimum:
            raise ValueError(f'{name}: too few Shadowrocket rules ({len(kept)} < {minimum})')
        header = (
            f'# Shadowrocket-compatible rule mirror generated from {attribution}\n'
            f'# Source: {url}\n'
            f'# Surge-only rule types stripped: {json.dumps(skipped, sort_keys=True)}\n'
        )
        outputs[f'shadowrocket/rules/{name}.list'] = header + '\n'.join(kept) + '\n'
        stats[name] = {'rules': len(kept), 'skipped': skipped}

    for name, (rel_path, minimum, attribution) in LOCAL_SOURCES.items():
        src = ROOT / rel_path
        text = src.read_text(encoding='utf-8-sig')
        kept, skipped = filter_shadowrocket_rules(text, name)
        if len(kept) < minimum:
            raise ValueError(f'{name}: too few Shadowrocket rules ({len(kept)} < {minimum})')
        header = (
            f'# Shadowrocket-compatible rule mirror generated from {attribution}\n'
            f'# Source: {rel_path}\n'
            f'# Surge-only rule types stripped: {json.dumps(skipped, sort_keys=True)}\n'
        )
        outputs[f'shadowrocket/rules/{name}.list'] = header + '\n'.join(kept) + '\n'
        stats[name] = {'rules': len(kept), 'skipped': skipped}

    report_path = ROOT / 'report.json'
    report = json.loads(report_path.read_text(encoding='utf-8')) if report_path.exists() else {}
    report['shadowrocket'] = stats
    outputs['report.json'] = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n'

    for rel_path, content in outputs.items():
        atomic_write_text(ROOT / rel_path, content)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'Shadowrocket update failed: {exc}', file=sys.stderr)
        sys.exit(1)
