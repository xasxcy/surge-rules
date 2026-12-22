#!/usr/bin/env python3
"""Fetch upstream Surge/QX adblock modules and publish tab-preserving Surge .sgmodule files.

Generated outputs under modules/:
  1. modules/kokoryh-bilibili-keep-tabs.sgmodule
     Mirrors kokoryh/Sparkle bilibili.sgmodule while stripping bottom/top tab & Mine-page
     rebuilds (/x/resource/show/tab/v2, /x/resource/patch/tab, /x/v2/account/mine*).
  2. modules/ddgksf-keep-keep-tabs.sgmodule
     Converts ddgksf2013 KeepAds.conf (QX rewrite) to native Surge .sgmodule while
     removing the bottom-bar/home-tab purge (/config/v\\d/basic) so Schedule & all tabs remain.
  3. modules/ddgksf-adblock-keep-tabs.sgmodule
     Replacement for the defunct ddgksf2013/Modules/Adblock.sgmodule (HTTP 404): merges
     live upstream StartUpAds.conf + KeepAds.conf (tab-preserving) into one native Surge module.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from update import ROOT, atomic_write_text, fetch_bytes

SURGE_UA = {'User-Agent': 'Surge iOS/3000'}
DEFAULT_UA = {'User-Agent': 'surge-rules-updater/1.0'}

KOKORYH_BILI_URL = (
    'https://raw.githubusercontent.com/kokoryh/Sparkle/refs/heads/master/'
    'release/surge/module/bilibili.sgmodule'
)
DDGKSF_KEEP_URL = (
    'https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/KeepAds.conf'
)
DDGKSF_STARTUP_URL = 'https://ddgksf2013.top/rewrite/StartUpAds.conf'

# Patterns whose interception removes Keep/Bilibili tabs or Mine page; always stripped in QX conversions.
FORBIDDEN_TAB_PATTERNS = (
    re.compile(r'api\\?\.gotokeep\\?\.com.*config.*basic', re.IGNORECASE),
    re.compile(r'app\\?\.bilibili\\?\.com.*(?:resource.*show.*tab|v2.*account.*mine)', re.IGNORECASE),
)

# Exact substitutions for kokoryh/Sparkle bilibili.sgmodule (fail closed if upstream changes shape).
KOKORYH_PATCH_TAB_OLD = (
    r'^https:\/\/ap[ip]\.bilibili\.com\/x\/(?:resource\/(?:top\/activity|patch\/tab(?:\/v2)?)|vip\/ads\/materials)\?'
)
KOKORYH_PATCH_TAB_NEW = (
    r'^https:\/\/ap[ip]\.bilibili\.com\/x\/(?:resource\/top\/activity|vip\/ads\/materials)\?'
)
KOKORYH_JSON_OLD = (
    r'pattern=^https:\/\/app\.bilibili\.com\/x\/(?:resource\/show\/tab\/v2|v2\/(?:splash\/(?:show|event\/list2)|feed\/index(?:\/story)?|account\/(?:mine(?:\/ipad)?|myinfo)))\?'
)
KOKORYH_JSON_NEW = (
    r'pattern=^https:\/\/app\.bilibili\.com\/x\/v2\/(?:splash\/(?:show|event\/list2)|feed\/index(?:\/story)?|account\/myinfo)\?'
)

# Zero-conflict Map Local additions sourced from BiliUniverse/ADBlock (no overlapping scripts/gRPC).
BILIU_EXTRA_MAP_LOCALS = (
    '# --- Merged zero-conflict ad/tracking blocks from BiliUniverse/ADBlock ---',
    r'^https?:\/\/manga\.bilibili\.com\/twirp\/comic\.v\d\.Comic\/Flash data-type=text data="{}" status-code=200 header="Content-Type: application/json"',
    r'^https?:\/\/manga\.bilibili\.com\/twirp\/comic\.v\d\.Comic\/ListFlash data-type=text data="{}" status-code=200 header="Content-Type: application/json"',
    r'^https?:\/\/api\.vc\.bilibili\.com\/search_svr\/v\d\/Search\/recommend_words data-type=text data="{}" status-code=200 header="Content-Type: application/json"',
    r'^https?:\/\/api\.vc\.bilibili\.com\/topic_svr\/v1\/topic_svr data-type=text data="{}" status-code=200 header="Content-Type: application/json"',
    r'^https?:\/\/cm\.bilibili\.com\/cm\/api\/(?:conversion\/mobile\/v2|fees\/wise) data-type=text data="{}" status-code=200 header="Content-Type: application/json"',
    r'^https?:\/\/adtrack\.qianwen\.com\/v3\/ad\/(?:show\/)?bilibili data-type=text data="{}" status-code=200 header="Content-Type: application/json"',
    r'^https?:\/\/tkio-redirect\.solar-engine\.com\/receive\/turl\/ data-type=text data="{}" status-code=200 header="Content-Type: application/json"',
)
BILIU_EXTRA_MITM_HOSTS = (
    'manga.bilibili.com',
    'api.vc.bilibili.com',
    'cm.bilibili.com',
    'adtrack.qianwen.com',
    'tkio-redirect.solar-engine.com',
)


def patch_kokoryh_bilibili(raw_text: str) -> tuple[str, dict]:
    """Keep all kokoryh Bilibili adblock/enhancement features while preserving tabs and Mine page."""
    text = raw_text.replace('\r\n', '\n')
    if '#!name=' not in text or '[Script]' not in text:
        raise ValueError('kokoryh bilibili.sgmodule: unexpected upstream format')

    # Update metadata so Surge UI clearly distinguishes the customized module
    text, n_name = re.subn(
        r'^(#!name\s*=\s*)(.+)$',
        r'\1\2（保留Tab）',
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if n_name != 1:
        raise ValueError('kokoryh bilibili.sgmodule: failed to update #!name')

    text, n_desc = re.subn(
        r'^(#!desc\s*=\s*)(.+)$',
        r'\1\2｜自动同步自 kokoryh/Sparkle，已移除 Tab/我的页裁剪，并合并 BiliUniverse 零冲突漫画去广告与商业归因阻断',
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if n_desc != 1:
        raise ValueError('kokoryh bilibili.sgmodule: failed to update #!desc')

    if KOKORYH_PATCH_TAB_OLD not in text:
        raise ValueError('kokoryh bilibili.sgmodule: Map Local patch/tab pattern changed upstream')
    text = text.replace(KOKORYH_PATCH_TAB_OLD, KOKORYH_PATCH_TAB_NEW, 1)

    if KOKORYH_JSON_OLD not in text:
        raise ValueError('kokoryh bilibili.sgmodule: bilibili.json script pattern changed upstream')
    text = text.replace(KOKORYH_JSON_OLD, KOKORYH_JSON_NEW, 1)

    # Append BiliUniverse zero-conflict Map Local rules at the end of [Map Local]
    m_ml = re.search(r'(\[Map Local\][\s\S]*?)(\n\n?\[)', text)
    if not m_ml:
        raise ValueError('kokoryh bilibili.sgmodule: [Map Local] section not found')
    extra_block = '\n' + '\n'.join(BILIU_EXTRA_MAP_LOCALS)
    text = text[:m_ml.end(1)] + extra_block + text[m_ml.end(1):]

    # Merge additional MITM hostnames without duplicates
    m_mitm = re.search(r'^(hostname\s*=\s*%APPEND%\s*)(.+)$', text, flags=re.MULTILINE)
    if not m_mitm:
        raise ValueError('kokoryh bilibili.sgmodule: [MITM] hostname line not found')
    existing_hosts = [h.strip() for h in m_mitm.group(2).split(',') if h.strip()]
    merged_hosts = list(dict.fromkeys(existing_hosts + list(BILIU_EXTRA_MITM_HOSTS)))
    text = text[:m_mitm.start()] + m_mitm.group(1) + ', '.join(merged_hosts) + text[m_mitm.end():]

    # Post-check: fail closed if any tab/mine interception survived
    for forbidden in (r'show\/tab\/v2', r'patch\/tab', r'account\/(?:mine', r'mine(?:\/ipad)'):
        if forbidden in text:
            raise ValueError(f'kokoryh bilibili.sgmodule: forbidden pattern still present: {forbidden}')

    header_comment = (
        '# Auto-generated by xasxcy/surge-rules (scripts/update_modules.py)\n'
        f'# Upstream: {KOKORYH_BILI_URL}\n'
        '# Changes:\n'
        '#   1. Removed /x/resource/patch/tab(/v2), /x/resource/show/tab/v2, and /x/v2/account/mine(/ipad)\n'
        '#      from interception so Bilibili bottom/top tabs and Mine page remain intact.\n'
        '#   2. Merged zero-conflict [Map Local] ad/tracking blocks from BiliUniverse/ADBlock\n'
        '#      (BiliBili Comics ads, Bili commercial reporting, Qianwen/SolarEngine ad attribution, legacy hot topics).\n'
    )
    # Place comments after leading #!... metadata lines so Surge iOS/Mac always parses #!name/#!desc
    lines = text.rstrip().splitlines()
    meta_end = 0
    while meta_end < len(lines) and lines[meta_end].startswith('#!'):
        meta_end += 1
    rendered = '\n'.join(lines[:meta_end]) + '\n' + header_comment + '\n'.join(lines[meta_end:]) + '\n'
    return rendered, {
        'upstream': KOKORYH_BILI_URL,
        'stripped_endpoints': [
            '/x/resource/patch/tab(/v2)',
            '/x/resource/show/tab/v2',
            '/x/v2/account/mine(/ipad)',
        ],
        'merged_biliuniverse_map_locals': len(BILIU_EXTRA_MAP_LOCALS) - 1,
    }


def _quote_if_needed(token: str) -> str:
    if any(ch.isspace() for ch in token) or '"' in token:
        escaped = token.replace('\\', '\\\\').replace('"', '\\"')
        return f'"{escaped}"'
    return token


def _quote_script_pattern(pattern: str) -> str:
    if any(ch in pattern for ch in (',', ' ', '\t', '"')):
        escaped = pattern.replace('\\', '\\\\').replace('"', '\\"')
        return f'"{escaped}"'
    return pattern


def _script_name(prefix: str, pattern: str, script_url: str, used: set[str]) -> str:
    stem = Path(script_url.split('?', 1)[0]).stem
    stem = re.sub(r'[^A-Za-z0-9_.-]+', '_', stem).strip('_') or 'script'
    digest = hashlib.sha1(f'{pattern}|{script_url}'.encode('utf-8')).hexdigest()[:6]
    base = f'{prefix}.{stem}.{digest}'
    name = base
    idx = 2
    while name in used:
        name = f'{base}_{idx}'
        idx += 1
    used.add(name)
    return name


def parse_qx_rewrite(raw_text: str, prefix: str) -> dict:
    """Convert Quantumult X rewrite rules into Surge .sgmodule sections while filtering tab purges."""
    text = raw_text.replace('\r\n', '\n')
    stripped_head = text.lstrip()
    if stripped_head.startswith('<'):
        raise ValueError(f'{prefix}: upstream returned HTML instead of rewrite rules')

    rules: list[str] = []
    url_rewrites: list[str] = []
    map_locals: list[str] = []
    body_rewrites: list[str] = []
    scripts: list[str] = []
    hostnames: list[str] = []
    stripped_tab_lines: list[str] = []
    skipped_lines: list[str] = []
    used_script_names: set[str] = set()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(('#', ';', '//')):
            continue

        # hostname = a, b, c
        m_host = re.match(r'^hostname\s*=\s*(.+)$', line, flags=re.IGNORECASE)
        if m_host:
            for h in m_host.group(1).split(','):
                h = h.strip()
                if h and h not in ('%APPEND%', '%INSERT%'):
                    hostnames.append(h)
            continue

        # Tab-removal protection filter
        if any(pat.search(line) for pat in FORBIDDEN_TAB_PATTERNS):
            stripped_tab_lines.append(line)
            continue

        # QX host / host-suffix filter rules
        m_filter = re.match(r'^(host|host-suffix)\s*,\s*([^,\s]+)\s*,\s*([^,\s]+)$', line, flags=re.IGNORECASE)
        if m_filter:
            kind = 'DOMAIN' if m_filter.group(1).lower() == 'host' else 'DOMAIN-SUFFIX'
            domain = m_filter.group(2).strip()
            policy = m_filter.group(3).strip().upper()
            rules.append(f'{kind},{domain},{policy}')
            continue

        # QX URL rewrite actions
        m_url = re.match(r'^(\S+)\s+url\s+(\S+)(?:\s+(.*))?$', line)
        if not m_url:
            skipped_lines.append(line)
            continue

        pattern, action, rest = m_url.group(1), m_url.group(2).lower(), (m_url.group(3) or '').strip()

        if action == 'reject':
            url_rewrites.append(f'{pattern} - reject')
        elif action == 'reject-200':
            map_locals.append(f'{pattern} data-type=text data="" status-code=200')
        elif action == 'reject-dict':
            map_locals.append(
                f'{pattern} data-type=text data="{{}}" status-code=200 header="Content-Type: application/json"'
            )
        elif action == 'reject-array':
            map_locals.append(
                f'{pattern} data-type=text data="[]" status-code=200 header="Content-Type: application/json"'
            )
        elif action == 'reject-img':
            # Standard 1x1 transparent GIF via Surge [Map Local] (Surge URL Rewrite only allows header/302/307/reject)
            map_locals.append(
                f'{pattern} data-type=base64 data="R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7" '
                'status-code=200 header="Content-Type: image/gif"'
            )
        elif action == 'script-response-body' and rest:
            sname = _script_name(prefix, pattern, rest, used_script_names)
            scripts.append(
                f'{sname} = type=http-response,pattern={_quote_script_pattern(pattern)},requires-body=1,max-size=-1,script-path={rest}'
            )
        elif action == 'script-response-header' and rest:
            sname = _script_name(prefix, pattern, rest, used_script_names)
            scripts.append(
                f'{sname} = type=http-response,pattern={_quote_script_pattern(pattern)},requires-body=0,script-path={rest}'
            )
        elif action == 'script-analyze-echo-response' and rest:
            sname = _script_name(prefix, pattern, rest, used_script_names)
            scripts.append(
                f'{sname} = type=http-request,pattern={_quote_script_pattern(pattern)},requires-body=1,max-size=-1,script-path={rest}'
            )
        elif action == 'jsonjq-response-body' and rest:
            body_rewrites.append(f'http-response-jq {pattern} {rest}')
        elif action in ('response-body', 'request-body') and rest:
            marker = f' {action} '
            if marker not in rest:
                skipped_lines.append(line)
                continue
            find_expr, replace_expr = rest.split(marker, 1)
            surge_dir = 'http-response' if action == 'response-body' else 'http-request'
            body_rewrites.append(
                f'{surge_dir} {pattern} {_quote_if_needed(find_expr.strip())} {_quote_if_needed(replace_expr.strip())}'
            )
        else:
            skipped_lines.append(line)

    return {
        'rules': list(dict.fromkeys(rules)),
        'url_rewrites': list(dict.fromkeys(url_rewrites)),
        'map_locals': list(dict.fromkeys(map_locals)),
        'body_rewrites': list(dict.fromkeys(body_rewrites)),
        'scripts': scripts,
        'hostnames': list(dict.fromkeys(hostnames)),
        'stripped_tab_lines': stripped_tab_lines,
        'skipped_lines': skipped_lines,
    }


def render_sgmodule(
    *,
    name: str,
    desc: str,
    sources: list[str],
    parts: list[dict],
    category: str = 'AdBlock',
) -> str:
    """Merge parsed QX parts into a valid native Surge .sgmodule document."""
    rules = list(dict.fromkeys(r for p in parts for r in p['rules']))
    url_rewrites = list(dict.fromkeys(r for p in parts for r in p['url_rewrites']))
    map_locals = list(dict.fromkeys(r for p in parts for r in p['map_locals']))
    body_rewrites = list(dict.fromkeys(r for p in parts for r in p['body_rewrites']))
    scripts = list(dict.fromkeys(r for p in parts for r in p['scripts']))
    hostnames = list(dict.fromkeys(h for p in parts for h in p['hostnames']))
    stripped = [s for p in parts for s in p['stripped_tab_lines']]

    out: list[str] = [
        f'#!name={name}',
        f'#!desc={desc}',
        f'#!category={category}',
        '# Auto-generated by xasxcy/surge-rules (scripts/update_modules.py)',
    ]
    for src in sources:
        out.append(f'# Upstream: {src}')
    if stripped:
        out.append(f'# Tab-preserving filter removed {len(stripped)} rule(s):')
        for item in stripped:
            out.append(f'#   - {item}')

    if rules:
        out.extend(['', '[Rule]'])
        out.extend(rules)
    if url_rewrites:
        out.extend(['', '[URL Rewrite]'])
        out.extend(url_rewrites)
    if map_locals:
        out.extend(['', '[Map Local]'])
        out.extend(map_locals)
    if body_rewrites:
        out.extend(['', '[Body Rewrite]'])
        out.extend(body_rewrites)
    if scripts:
        out.extend(['', '[Script]'])
        out.extend(scripts)
    if hostnames:
        out.extend(['', '[MITM]', 'hostname = %APPEND% ' + ', '.join(hostnames)])

    return '\n'.join(out) + '\n'


def build_modules() -> tuple[dict[str, str], dict]:
    outputs: dict[str, str] = {}
    stats: dict = {}

    # 1. kokoryh/Sparkle bilibili.sgmodule (tab-preserving)
    kokoryh_raw = fetch_bytes(KOKORYH_BILI_URL, headers=DEFAULT_UA).decode('utf-8-sig')
    kokoryh_patched, kokoryh_meta = patch_kokoryh_bilibili(kokoryh_raw)
    outputs['modules/kokoryh-bilibili-keep-tabs.sgmodule'] = kokoryh_patched
    stats['kokoryh_bilibili_keep_tabs'] = kokoryh_meta

    # 2. ddgksf2013 KeepAds.conf (tab-preserving)
    keep_raw = fetch_bytes(DDGKSF_KEEP_URL, headers=DEFAULT_UA).decode('utf-8-sig')
    keep_parsed = parse_qx_rewrite(keep_raw, prefix='ddgksf.keep')
    if len(keep_parsed['stripped_tab_lines']) < 1:
        raise ValueError('ddgksf KeepAds.conf: expected to strip /config/v\\d/basic tab rule, found 0')
    if len(keep_parsed['map_locals']) + len(keep_parsed['url_rewrites']) < 10:
        raise ValueError('ddgksf KeepAds.conf: unexpectedly few adblock rules')
    if len(keep_parsed['scripts']) < 2:
        raise ValueError('ddgksf KeepAds.conf: expected people/my and feed/course scripts to remain')

    outputs['modules/ddgksf-keep-keep-tabs.sgmodule'] = render_sgmodule(
        name='Keep 超级净化（保留日程Tab）',
        desc='自动同步自 ddgksf2013/KeepAds.conf，已移除底部栏/首页 Tab 裁剪（保留日程等全部 Tab），其余去广告全部保留',
        sources=[DDGKSF_KEEP_URL],
        parts=[keep_parsed],
    )
    stats['ddgksf_keep_keep_tabs'] = {
        'map_locals': len(keep_parsed['map_locals']),
        'scripts': len(keep_parsed['scripts']),
        'stripped_tab_lines': keep_parsed['stripped_tab_lines'],
        'skipped_lines': len(keep_parsed['skipped_lines']),
    }

    # 3. ddgksf2013 StartUpAds.conf + KeepAds.conf (replacement for defunct Adblock.sgmodule)
    # Note: ddgksf2013.top requires Surge User-Agent; if temporarily unreachable or HTML-gated,
    # fall back to existing committed module rather than failing core rule updates? No: fail loudly
    # unless explicitly allowed, so CI catches upstream drift immediately.
    startup_raw = fetch_bytes(DDGKSF_STARTUP_URL, headers=SURGE_UA).decode('utf-8-sig')
    startup_parsed = parse_qx_rewrite(startup_raw, prefix='ddgksf.startup')
    total_startup = (
        len(startup_parsed['map_locals'])
        + len(startup_parsed['url_rewrites'])
        + len(startup_parsed['scripts'])
        + len(startup_parsed['body_rewrites'])
    )
    if total_startup < 300:
        raise ValueError(f'ddgksf StartUpAds.conf: unexpectedly few rules ({total_startup})')

    outputs['modules/ddgksf-adblock-keep-tabs.sgmodule'] = render_sgmodule(
        name='墨鱼综合去广告（保留Keep/B站Tab）',
        desc='替代已失效的 ddgksf2013/Modules/Adblock.sgmodule：自动合并 StartUpAds + KeepAds，已移除 Keep 底部/日程 Tab 裁剪并屏蔽 B 站 Tab 裁剪',
        sources=[DDGKSF_STARTUP_URL, DDGKSF_KEEP_URL],
        parts=[startup_parsed, keep_parsed],
    )
    stats['ddgksf_adblock_keep_tabs'] = {
        'rules': len(startup_parsed['rules']) + len(keep_parsed['rules']),
        'url_rewrites': len(startup_parsed['url_rewrites']) + len(keep_parsed['url_rewrites']),
        'map_locals': len(startup_parsed['map_locals']) + len(keep_parsed['map_locals']),
        'body_rewrites': len(startup_parsed['body_rewrites']) + len(keep_parsed['body_rewrites']),
        'scripts': len(startup_parsed['scripts']) + len(keep_parsed['scripts']),
        'stripped_tab_lines': startup_parsed['stripped_tab_lines'] + keep_parsed['stripped_tab_lines'],
        'skipped_lines': len(startup_parsed['skipped_lines']) + len(keep_parsed['skipped_lines']),
    }

    return outputs, stats


def main() -> int:
    outputs, stats = build_modules()
    for rel_path, content in outputs.items():
        atomic_write_text(ROOT / rel_path, content)
    report_path = ROOT / 'report.json'
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding='utf-8'))
    else:
        report = {}
    report['modules'] = stats
    atomic_write_text(report_path, json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(f'Module update failed: {exc}', file=sys.stderr)
        sys.exit(1)
