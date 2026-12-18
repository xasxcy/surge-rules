#!/usr/bin/env python3
"""Check generated service coverage and guard against unsafe scope expansion."""
from update import ROOT, rules, reviewed_domain


def load(path):
    return rules((ROOT / path).read_text())


if __name__ == '__main__':
    groups = {name: load(f'rules/{name}.list') for name in ('claude', 'gemini', 'openai', 'meta-ai')}
    for name, entries in groups.items():
        assert len(entries) == len(set(entries)), f'{name}: duplicate rules'
        approved = load(f'curated/{name}.list')
        assert set(approved) <= set(entries), f'{name}: missing curated rules'
        assert all(not entry.startswith(('IP-', 'DOMAIN-REGEX,')) for entry in entries), name
    for name, files in {
        'claude': ('Claude', 'Anthropic'),
        'gemini': ('Gemini', 'BardAI'),
    }.items():
        for filename in files:
            assert set(load(f'vendor/blackmatrix7/rules/{filename}.list')) <= set(groups[name]), filename
    assert set(load('rules/sukka-gemini-additions.list')) <= set(groups['gemini'])
    for group, hosts in {
        'claude': ('bridge.claudeusercontent.com', 'widget.claudemcpcontent.com', 'servd-anthropic-website.b-cdn.net'),
        'gemini': ('aicode.googleapis.com', 'businessaicode.googleapis.com', 'notebooklm.google.com'),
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
    assert load('rules/claude-ip.list') == ['IP-ASN,399358,no-resolve']
    assert all(line.endswith(',no-resolve') and line.startswith(('IP-CIDR,', 'IP-CIDR6,')) for line in load('rules/openai-voice-ip.list'))
    print('Generated service rule checks passed.')
