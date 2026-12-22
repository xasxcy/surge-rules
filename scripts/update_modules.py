#!/usr/bin/env python3
"""Fetch upstream Surge/QX/Loon adblock modules and publish fixed Surge .sgmodule files.

Generated outputs under modules/:
  1. modules/kokoryh-bilibili-keep-tabs.sgmodule
     Mirrors kokoryh/Sparkle bilibili.sgmodule while stripping bottom/top tab & Mine-page
     rebuilds and merging zero-conflict Map Local rules from BiliUniverse/ADBlock.
  2. modules/ddgksf-keep-keep-tabs.sgmodule
     Converts ddgksf2013 KeepAds.conf (QX rewrite) to native Surge .sgmodule while
     removing the bottom-bar/home-tab purge (/config/v\\d/basic) so Schedule & all tabs remain.
  3. modules/ddgksf-adblock-keep-tabs.sgmodule
     Replacement for the defunct ddgksf2013/Modules/Adblock.sgmodule (HTTP 404): merges
     live upstream StartUpAds.conf + KeepAds.conf (tab-preserving) into one native Surge module.
  4. modules/ddgksf-startup-ads.sgmodule
     Standalone conversion of ddgksf2013 StartUpAds.conf (墨鱼去开屏 2.0) with unique script names.
  5. modules/netease-adblock-keep-tabs.sgmodule
     Converts ddgksf2013 NeteaseAds.conf with unique script names, binary-body-mode=1 for
     EAPI AES binary payloads, and strips /link/home/framework/tab to preserve all bottom tabs.
  6. modules/xhs-adblock-feed-time.sgmodule + modules/scripts/xhs-adblock-feed-time.js
     Converts Kelee/RuCu6 RedPaper_remove_ads.lpx to native Surge .sgmodule (fixing duplicate
     script names & jq string-type bugs) and chains meichiny/rednote-feed-time into homefeed.
  7. modules/kelee-amap-adblock.sgmodule
     Converts Kelee Amap_remove_ads.lpx (pure native jq + Map Local, inlining updatable.jq &
     search_poi_detail.jq and merging same-URL jq pipelines).
  8. modules/kelee-zhihu-adblock.sgmodule
     Converts Kelee Zhihu_remove_ads.lpx (pure native jq + Map Local, HTTPDNS/QUIC strip).
  9. modules/kelee-weibo-adblock.sgmodule
     Converts Kelee/RuCu6 Weibo_remove_ads.lpx for domestic Weibo with unique script names.
  10. modules/kelee-caiyun-adblock.sgmodule
      Converts Kelee/RuCu6 ColorfulClouds_remove_ads.lpx (fixing missing wrapper.cyapi.cn MITM).
  11. modules/ddgksf-weibo-intl-adblock.sgmodule
      Extracts the Weibo International section from ddgksf2013 WeiboAds.conf with unique script
      names and scoped MITM hostnames.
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
DDGKSF_NETEASE_URL = (
    'https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/NeteaseAds.conf'
)
DDGKSF_WEIBO_URL = (
    'https://raw.githubusercontent.com/ddgksf2013/Rewrite/master/AdBlock/WeiboAds.conf'
)
KELEE_XHS_LPX_URL = 'https://kelee.one/Tool/Loon/Lpx/RedPaper_remove_ads.lpx'
KELEE_XHS_JS_URL = 'https://kelee.one/Resource/JavaScript/RedPaper/RedPaper_remove_ads.js'
KELEE_AMAP_LPX_URL = 'https://kelee.one/Tool/Loon/Lpx/Amap_remove_ads.lpx'
KELEE_ZHIHU_LPX_URL = 'https://kelee.one/Tool/Loon/Lpx/Zhihu_remove_ads.lpx'
KELEE_WEIBO_LPX_URL = 'https://kelee.one/Tool/Loon/Lpx/Weibo_remove_ads.lpx'
KELEE_CAIYUN_LPX_URL = 'https://kelee.one/Tool/Loon/Lpx/ColorfulClouds_remove_ads.lpx'
MEICHINY_XHS_FEED_TIME_JS_URL = (
    'https://raw.githubusercontent.com/meichiny/rednote-feed-time/rewrite-rule/'
    'modules/shadowrocket/rednote-feed-time.js'
)
HOSTED_XHS_JS_URL = (
    'https://raw.githubusercontent.com/xasxcy/surge-rules/main/'
    'modules/scripts/xhs-adblock-feed-time.js'
)

# Patterns whose interception removes Keep/Bilibili/NetEase tabs or Mine page; always stripped in QX conversions.
FORBIDDEN_TAB_PATTERNS = (
    re.compile(r'api\\?\.gotokeep\\?\.com.*config.*basic', re.IGNORECASE),
    re.compile(r'app\\?\.bilibili\\?\.com.*(?:resource.*show.*tab|v2.*account.*mine)', re.IGNORECASE),
    re.compile(r'music\\?\.163\\?\.com.*link.*home.*framework.*tab', re.IGNORECASE),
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


def _normalize_qx_query_pattern(pattern: str) -> str:
    """Allow query parameters in any order when a QX pattern specifies ?key=val."""
    return re.sub(r'\\\?(?=[A-Za-z0-9_.-]+=)', r'\\?(?:[^#?&]+&)*', pattern)


def parse_qx_rewrite(raw_text: str, prefix: str, *, binary_body_mode: bool = False) -> dict:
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

        pattern = _normalize_qx_query_pattern(m_url.group(1))
        action, rest = m_url.group(2).lower(), (m_url.group(3) or '').strip()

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
            bin_opt = ',binary-body-mode=1' if binary_body_mode else ''
            scripts.append(
                f'{sname} = type=http-response,pattern={_quote_script_pattern(pattern)},requires-body=1{bin_opt},max-size=-1,script-path={rest}'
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


def _loon_json_val_to_jq(val: str) -> str:
    """Convert a Loon response.json.replace value string into a proper jq literal (fixing Script-Hub string bug)."""
    raw = val.strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return json.dumps(raw, ensure_ascii=False)
    return json.dumps(parsed, ensure_ascii=False, separators=(',', ':'))


def _loon_path_to_jq(path: str) -> str:
    clean = path.strip()
    if clean.startswith('$.'):
        clean = clean[2:]
    elif clean.startswith('.'):
        clean = clean[1:]
    if not clean:
        raise ValueError(f'Empty Loon json path: {path!r}')
    segs = clean.split('.')
    out: list[str] = []
    for seg in segs:
        if not seg:
            raise ValueError(f'Invalid Loon json path segment in {path!r}')
        if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', seg):
            out.append(f'.{seg}')
        else:
            out.append(f'.{json.dumps(seg, ensure_ascii=False)}')
    return ''.join(out)


def _strip_jq_comments_and_flatten(src: str) -> str:
    """Strip # comments outside double-quoted strings and collapse to a single-line jq program."""
    parts: list[str] = []
    for line in src.splitlines():
        in_str = False
        esc = False
        cut = len(line)
        for idx, ch in enumerate(line):
            if in_str:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == '#':
                    cut = idx
                    break
        piece = line[:cut].strip()
        if piece:
            parts.append(piece)
    return ' '.join(parts)


def _combine_jq_stages(stages: list[str]) -> str:
    """Chain multiple jq stages for the same URL pattern safely (wrapping def/pipe stages)."""
    if len(stages) == 1:
        return stages[0]
    wrapped: list[str] = []
    for expr in stages:
        s = expr.strip()
        if 'def ' in s or '|' in s:
            wrapped.append(f'({s})')
        else:
            wrapped.append(s)
    return ' | '.join(wrapped)


def parse_loon_lpx(
    raw_text: str,
    prefix: str,
    *,
    script_url_override: str | None = None,
    pattern_overrides: dict[str, str] | None = None,
    script_arguments: dict[str, str] | None = None,
    extra_hostnames: list[str] | None = None,
) -> dict:
    """Convert Loon 3.x .lpx plugin into native Surge sections (fail-closed on unknown syntax)."""
    text = raw_text.replace('\r\n', '\n')
    if text.lstrip().startswith('<') or ('[MitM]' not in text and '[MITM]' not in text):
        raise ValueError(f'{prefix}: unexpected Loon .lpx upstream content')

    rules: list[str] = []
    url_rewrites: list[str] = []
    map_locals: list[str] = []
    jq_by_pattern: dict[str, list[str]] = {}
    scripts: list[str] = []
    hostnames: list[str] = []
    used_script_names: set[str] = set()
    fetched_jq_files: list[str] = []
    section = ''

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(('#', ';', '//')):
            continue
        m_sec = re.fullmatch(r'\[([^\]]+)\]', line)
        if m_sec:
            section = m_sec.group(1).strip().lower()
            continue

        if section == 'rule':
            compact = re.sub(r'\s*,\s*', ',', line)
            rules.append(compact)
        elif section == 'mitm':
            m_host = re.match(r'^hostname\s*=\s*(.+)$', line, flags=re.IGNORECASE)
            if not m_host:
                raise ValueError(f'{prefix}: unsupported [MitM] line: {line}')
            for h in m_host.group(1).split(','):
                h = h.strip()
                if h and h not in ('%APPEND%', '%INSERT%'):
                    hostnames.append(h)
        elif section == 'rewrite':
            m_rw = re.match(
                r'^(request|response)\s+if\s+\$\{url\}\s*~=\s*/(.+?)/[a-z]*\s+then\s+(.+)$',
                line,
            )
            if not m_rw:
                raise ValueError(f'{prefix}: unsupported [Rewrite] line: {line}')
            direction, pattern, action = m_rw.group(1), m_rw.group(2), m_rw.group(3).strip()
            if action == 'reject_dict(200)':
                map_locals.append(
                    f'{pattern} data-type=text data="{{}}" status-code=200 header="Content-Type: application/json"'
                )
            elif action == 'reject_img(200)':
                map_locals.append(
                    f'{pattern} data-type=base64 data="R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7" '
                    'status-code=200 header="Content-Type: image/gif"'
                )
            elif action == 'reject_200':
                map_locals.append(f'{pattern} data-type=text data="" status-code=200')
            elif action == 'reject':
                url_rewrites.append(f'{pattern} - reject')
            elif direction == 'response' and action.startswith('response.json.replace(') and action.endswith(')'):
                inner = action[len('response.json.replace('):-1]
                args = json.loads(f'[{inner}]')
                if len(args) != 2:
                    raise ValueError(f'{prefix}: invalid response.json.replace args: {line}')
                paths, vals = args
                if isinstance(paths, str) and isinstance(vals, str):
                    paths, vals = [paths], [vals]
                if not (isinstance(paths, list) and isinstance(vals, list) and len(paths) == len(vals)):
                    raise ValueError(f'{prefix}: mismatched response.json.replace arrays: {line}')
                jq_parts = [
                    f'{_loon_path_to_jq(p)} = {_loon_json_val_to_jq(v)}'
                    for p, v in zip(paths, vals)
                ]
                jq_by_pattern.setdefault(pattern, []).append(' | '.join(jq_parts))
            elif direction == 'response' and action.startswith('response.json.delete(') and action.endswith(')'):
                inner = action[len('response.json.delete('):-1]
                arg = json.loads(inner)
                paths = [arg] if isinstance(arg, str) else arg
                if not isinstance(paths, list) or not paths:
                    raise ValueError(f'{prefix}: invalid response.json.delete arg: {line}')
                del_args = ', '.join(_loon_path_to_jq(p) for p in paths)
                jq_by_pattern.setdefault(pattern, []).append(f'del({del_args})')
            elif direction == 'response' and action.startswith('response.json.jq(') and action.endswith(')'):
                inner = action[len('response.json.jq('):-1]
                expr = json.loads(inner)
                if not isinstance(expr, str) or not expr.strip():
                    raise ValueError(f'{prefix}: invalid response.json.jq arg: {line}')
                jq_by_pattern.setdefault(pattern, []).append(_strip_jq_comments_and_flatten(expr))
            elif direction == 'response' and action.startswith('response.json.jq_file(') and action.endswith(')'):
                inner = action[len('response.json.jq_file('):-1]
                jq_url = json.loads(inner)
                if not isinstance(jq_url, str) or not jq_url.startswith('http'):
                    raise ValueError(f'{prefix}: invalid response.json.jq_file url: {line}')
                jq_raw = fetch_bytes(jq_url, headers=SURGE_UA).decode('utf-8-sig')
                jq_flat = _strip_jq_comments_and_flatten(jq_raw)
                if not jq_flat:
                    raise ValueError(f'{prefix}: empty jq_file from {jq_url}')
                fetched_jq_files.append(jq_url)
                jq_by_pattern.setdefault(pattern, []).append(jq_flat)
            else:
                raise ValueError(f'{prefix}: unsupported Loon rewrite action: {line}')
        elif section == 'script':
            m_sc = re.match(
                r'^(request|response)\s+if\s+\$\{url\}\s*~=\s*/(.+?)/[a-z]*\s+then\s+script\("([^"]+)"\)(.*)$',
                line,
            )
            if not m_sc:
                raise ValueError(f'{prefix}: unsupported [Script] line: {line}')
            direction, pattern, script_url, opts = m_sc.group(1), m_sc.group(2), m_sc.group(3), m_sc.group(4)
            if pattern_overrides and pattern in pattern_overrides:
                pattern = pattern_overrides[pattern]
            final_url = script_url_override or script_url
            req_body = '1' if 'requires_body=true' in opts else '0'
            bin_opt = ',binary-body-mode=1' if 'binary_body_mode=true' in opts else ''
            arg_opt = ''
            if script_arguments and pattern in script_arguments:
                arg_val = script_arguments[pattern].replace('"', '\\"')
                arg_opt = f',argument="{arg_val}"'
            surge_type = 'http-response' if direction == 'response' else 'http-request'
            sname = _script_name(prefix, pattern, final_url, used_script_names)
            scripts.append(
                f'{sname} = type={surge_type},pattern={_quote_script_pattern(pattern)}{arg_opt},requires-body={req_body}{bin_opt},max-size=-1,script-path={final_url}'
            )
        else:
            raise ValueError(f'{prefix}: unsupported section [{section}] line: {line}')

    body_rewrites: list[str] = []
    for pattern, stages in jq_by_pattern.items():
        combined = _combine_jq_stages(stages)
        if "'" in combined:
            raise ValueError(f'{prefix}: jq expression contains single quote, unsupported by single-quoted Surge syntax: {pattern}')
        body_rewrites.append(f"http-response-jq {pattern} '{combined}'")

    if extra_hostnames:
        hostnames.extend(extra_hostnames)

    return {
        'rules': list(dict.fromkeys(rules)),
        'url_rewrites': list(dict.fromkeys(url_rewrites)),
        'map_locals': list(dict.fromkeys(map_locals)),
        'body_rewrites': list(dict.fromkeys(body_rewrites)),
        'scripts': scripts,
        'hostnames': list(dict.fromkeys(hostnames)),
        'stripped_tab_lines': [],
        'skipped_lines': [],
        'fetched_jq_files': fetched_jq_files,
    }


def extract_ddgksf_weibo_intl(raw_text: str) -> str:
    """Extract only the Weibo International section from ddgksf2013 WeiboAds.conf with scoped MITM."""
    text = raw_text.replace('\r\n', '\n')
    marker = '# ======= 微博国际版 ======= #'
    if marker not in text:
        raise ValueError('ddgksf WeiboAds.conf: Weibo International section header not found')
    intl_part = text.split(marker, 1)[1]
    scoped_header = (
        'hostname = weibointl.api.weibo.cn, weibointl.api.weibo.com, '
        'api.weibo.cn, mapi.weibo.cn, api.weibo.com, mapi.weibo.com, '
        'sdkapp.uve.weibo.com, wbapp.uve.weibo.com\n'
        'host, sdkapp.uve.weibo.com, direct\n'
    )
    return scoped_header + intl_part


def build_xhs_merged_js(kelee_js: str, feed_time_js: str) -> str:
    """Merge meichiny/rednote-feed-time into Kelee/RuCu6 RedPaper_remove_ads.js homefeed branch."""
    k_text = kelee_js.replace('\r\n', '\n')
    f_text = feed_time_js.replace('\r\n', '\n')

    # Verify upstream rednote-feed-time helper structure & extract helpers cleanly
    m_helpers = re.search(
        r'(function decodeTimestamp\(noteId\)[\s\S]*?function processItem\(item\)[\s\S]*?\n\})\n\nif \(Array\.isArray\(obj\?\.data\)\)',
        f_text,
    )
    if not m_helpers:
        raise ValueError('meichiny rednote-feed-time.js: upstream helper anchor changed')
    helpers_body = m_helpers.group(1)

    homefeed_anchor = '    obj.data = newItems;\n  }\n} else if (url.includes("/v10/note/video/save")) {'
    if homefeed_anchor not in k_text:
        raise ValueError('Kelee RedPaper_remove_ads.js: /v6/homefeed anchor changed upstream')

    fallback_anchor = '} else {\n  $done({});\n}\n\n$done({ body: JSON.stringify(obj) });'
    if fallback_anchor not in k_text:
        raise ValueError('Kelee RedPaper_remove_ads.js: final else/$done anchor changed upstream')

    merged = k_text.replace(
        homefeed_anchor,
        '    obj.data = newItems;\n  }\n  if (__xhsIsFeedTimeEnabled()) {\n    __xhsApplyFeedTime(obj);\n  }\n} else if (url.includes("/v10/note/video/save")) {',
        1,
    )
    merged = merged.replace(
        fallback_anchor,
        '} else if (/\\/api\\/sns\\/v\\d+\\/homefeed(?:\\?|$)/.test(url)) {\n'
        '  if (__xhsIsFeedTimeEnabled()) {\n'
        '    __xhsApplyFeedTime(obj);\n'
        '  } else {\n'
        '    $done({});\n'
        '  }\n'
        '} else {\n'
        '  $done({});\n'
        '}\n\n'
        '$done({ body: JSON.stringify(obj) });',
        1,
    )

    indented_helpers = '\n'.join('  ' + ln if ln else '' for ln in helpers_body.splitlines())
    helper_block = (
        '\n\n// --- Merged from meichiny/rednote-feed-time (auto-synced by xasxcy/surge-rules) ---\n'
        'function __xhsIsFeedTimeEnabled() {\n'
        '  if (typeof $argument === "undefined" || $argument === null) return false;\n'
        '  let raw = $argument;\n'
        '  if (typeof raw === "object") {\n'
        '    raw = raw.feedTime ?? raw.show_feed_time ?? "";\n'
        '  }\n'
        '  let val = String(raw).trim();\n'
        '  const m = val.match(/(?:^|[&,;\\s])(?:feedTime|show_feed_time)\\s*=\\s*([^&,;\\s]+)/i);\n'
        '  if (m) val = m[1];\n'
        '  const lower = val.trim().toLowerCase();\n'
        '  return lower === "true" || lower === "1" || lower === "on" || lower === "yes" || lower === "开启";\n'
        '}\n\n'
        'function __xhsApplyFeedTime(feedObj) {\n'
        '  if (!Array.isArray(feedObj?.data)) return;\n'
        '  const thisYear = new Date().getFullYear();\n'
        f'{indented_helpers}\n'
        '  for (const item of feedObj.data) {\n'
        '    processItem(item);\n'
        '  }\n'
        '}\n'
    )
    banner = (
        '// Auto-generated by xasxcy/surge-rules (scripts/update_modules.py)\n'
        f'// AdBlock & Watermark upstream: {KELEE_XHS_JS_URL}\n'
        f'// Feed-time upstream: {MEICHINY_XHS_FEED_TIME_JS_URL}\n\n'
    )
    return banner + merged.rstrip() + helper_block


def render_sgmodule(
    *,
    name: str,
    desc: str,
    sources: list[str],
    parts: list[dict],
    category: str = 'AdBlock',
    arguments: str | None = None,
    arguments_desc: str | None = None,
) -> str:
    """Merge parsed QX/Loon parts into a valid native Surge .sgmodule document."""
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
    ]
    if arguments:
        out.append(f'#!arguments={arguments}')
    if arguments_desc:
        out.append(f'#!arguments-desc={arguments_desc}')
    out.append('# Auto-generated by xasxcy/surge-rules (scripts/update_modules.py)')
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

    # 4. Standalone ddgksf2013 StartUpAds.conf (墨鱼去开屏 2.0)
    outputs['modules/ddgksf-startup-ads.sgmodule'] = render_sgmodule(
        name='墨鱼去开屏 2.0（自托管修复版）',
        desc='自动同步自 ddgksf2013/StartUpAds.conf，已修复脚本重名覆盖与查询参数顺序兼容，保留全部应用原生 Tab',
        sources=[DDGKSF_STARTUP_URL],
        parts=[startup_parsed],
    )
    stats['ddgksf_startup_ads'] = {
        'rules': len(startup_parsed['rules']),
        'url_rewrites': len(startup_parsed['url_rewrites']),
        'map_locals': len(startup_parsed['map_locals']),
        'body_rewrites': len(startup_parsed['body_rewrites']),
        'scripts': len(startup_parsed['scripts']),
        'stripped_tab_lines': startup_parsed['stripped_tab_lines'],
        'skipped_lines': len(startup_parsed['skipped_lines']),
    }

    # 5. ddgksf2013 NeteaseAds.conf (tab-preserving + binary-body-mode=1 + unique script names)
    netease_raw = fetch_bytes(DDGKSF_NETEASE_URL, headers=DEFAULT_UA).decode('utf-8-sig')
    netease_parsed = parse_qx_rewrite(netease_raw, prefix='ddgksf.netease', binary_body_mode=True)
    if len(netease_parsed['stripped_tab_lines']) < 1:
        raise ValueError('ddgksf NeteaseAds.conf: expected to strip /link/home/framework/tab rule, found 0')
    if len(netease_parsed['scripts']) < 20:
        raise ValueError(f'ddgksf NeteaseAds.conf: unexpectedly few scripts ({len(netease_parsed["scripts"])})')
    if len(netease_parsed['map_locals']) < 5:
        raise ValueError(f'ddgksf NeteaseAds.conf: unexpectedly few map_locals ({len(netease_parsed["map_locals"])})')

    outputs['modules/netease-adblock-keep-tabs.sgmodule'] = render_sgmodule(
        name='网易云音乐净化（保留底栏Tab）',
        desc='自动同步自 ddgksf2013/NeteaseAds.conf，已移除底栏 Tab 裁剪、修复 23 条同名脚本互相覆盖，并补齐 Surge binary-body-mode=1 以正确处理 EAPI 加密响应',
        sources=[DDGKSF_NETEASE_URL],
        parts=[netease_parsed],
    )
    stats['netease_adblock_keep_tabs'] = {
        'map_locals': len(netease_parsed['map_locals']),
        'scripts': len(netease_parsed['scripts']),
        'stripped_tab_lines': netease_parsed['stripped_tab_lines'],
        'skipped_lines': len(netease_parsed['skipped_lines']),
    }

    # 6. Xiaohongshu combined module: Kelee/RuCu6 RedPaper_remove_ads + meichiny/rednote-feed-time
    kelee_xhs_lpx = fetch_bytes(KELEE_XHS_LPX_URL, headers=SURGE_UA).decode('utf-8-sig')
    kelee_xhs_js = fetch_bytes(KELEE_XHS_JS_URL, headers=SURGE_UA).decode('utf-8-sig')
    meichiny_feed_js = fetch_bytes(MEICHINY_XHS_FEED_TIME_JS_URL, headers=DEFAULT_UA).decode('utf-8-sig')

    xhs_merged_js = build_xhs_merged_js(kelee_xhs_js, meichiny_feed_js)
    xhs_homefeed_pat = r'^https:\/\/(?:edith|rec)\.xiaohongshu\.com\/api\/sns\/v\d+\/homefeed\?'
    xhs_parsed = parse_loon_lpx(
        kelee_xhs_lpx,
        prefix='xhs.adblock',
        script_url_override=HOSTED_XHS_JS_URL,
        pattern_overrides={
            r'^https:\/\/(?:edith|rec)\.xiaohongshu\.com\/api\/sns\/v6\/homefeed\?': xhs_homefeed_pat,
        },
        script_arguments={
            xhs_homefeed_pat: 'feedTime={{{show_feed_time}}}',
        },
    )
    if len(xhs_parsed['scripts']) < 12:
        raise ValueError(f'Kelee RedPaper_remove_ads.lpx: unexpectedly few scripts ({len(xhs_parsed["scripts"])})')
    if len(xhs_parsed['body_rewrites']) < 4:
        raise ValueError(f'Kelee RedPaper_remove_ads.lpx: unexpectedly few jq rewrites ({len(xhs_parsed["body_rewrites"])})')

    outputs['modules/scripts/xhs-adblock-feed-time.js'] = xhs_merged_js
    outputs['modules/xhs-adblock-feed-time.sgmodule'] = render_sgmodule(
        name='小红书去广告去水印 + Feed 发帖时间',
        desc='自动同步自可莉/RuCu6 RedPaper_remove_ads（明文去广告+无水印+QUIC阻断）并融合 meichiny/rednote-feed-time（首页笔记标题前置发帖时间，可在模块参数中随时开关，默认关闭），已修复 Script-Hub 脚本重名覆盖与 jq 类型错误，零冲突保留原版 Tab',
        sources=[KELEE_XHS_LPX_URL, KELEE_XHS_JS_URL, MEICHINY_XHS_FEED_TIME_JS_URL],
        parts=[xhs_parsed],
        arguments='show_feed_time:false',
        arguments_desc=r'show_feed_time: 是否在首页 Feed 笔记标题前显示发帖时间（默认关闭 false；设为 true 开启，false 关闭）',
    )
    stats['xhs_adblock_feed_time'] = {
        'rules': len(xhs_parsed['rules']),
        'map_locals': len(xhs_parsed['map_locals']),
        'body_rewrites': len(xhs_parsed['body_rewrites']),
        'scripts': len(xhs_parsed['scripts']),
        'merged_js_bytes': len(xhs_merged_js.encode('utf-8')),
    }

    # 7. Kelee Amap (高德地图去广告 · 纯原生 jq 版)
    kelee_amap_lpx = fetch_bytes(KELEE_AMAP_LPX_URL, headers=SURGE_UA).decode('utf-8-sig')
    kelee_amap_parsed = parse_loon_lpx(kelee_amap_lpx, prefix='kelee.amap')
    if len(kelee_amap_parsed['body_rewrites']) < 8 or len(kelee_amap_parsed['map_locals']) < 6:
        raise ValueError(
            f'Kelee Amap_remove_ads.lpx: unexpectedly few rules '
            f'(jq={len(kelee_amap_parsed["body_rewrites"])}, map_local={len(kelee_amap_parsed["map_locals"])})'
        )
    if len(kelee_amap_parsed['fetched_jq_files']) < 2:
        raise ValueError('Kelee Amap_remove_ads.lpx: expected to inline updatable.jq & search_poi_detail.jq')

    outputs['modules/kelee-amap-adblock.sgmodule'] = render_sgmodule(
        name='高德地图去广告（可莉纯 jq 版）',
        desc='自动同步自可莉 Amap_remove_ads.lpx，已将 updatable.jq 与 search_poi_detail.jq 内联并合并同路由 jq 管道，纯原生无 JS 混淆，保留底部导航 Tab',
        sources=[KELEE_AMAP_LPX_URL, *kelee_amap_parsed['fetched_jq_files']],
        parts=[kelee_amap_parsed],
    )
    stats['kelee_amap_adblock'] = {
        'map_locals': len(kelee_amap_parsed['map_locals']),
        'body_rewrites': len(kelee_amap_parsed['body_rewrites']),
        'inlined_jq_files': len(kelee_amap_parsed['fetched_jq_files']),
    }

    # 8. Kelee Zhihu (知乎去广告 · 纯原生 jq 版)
    kelee_zhihu_lpx = fetch_bytes(KELEE_ZHIHU_LPX_URL, headers=SURGE_UA).decode('utf-8-sig')
    kelee_zhihu_parsed = parse_loon_lpx(kelee_zhihu_lpx, prefix='kelee.zhihu')
    if len(kelee_zhihu_parsed['body_rewrites']) < 9 or len(kelee_zhihu_parsed['map_locals']) < 12:
        raise ValueError(
            f'Kelee Zhihu_remove_ads.lpx: unexpectedly few rules '
            f'(jq={len(kelee_zhihu_parsed["body_rewrites"])}, map_local={len(kelee_zhihu_parsed["map_locals"])})'
        )

    outputs['modules/kelee-zhihu-adblock.sgmodule'] = render_sgmodule(
        name='知乎去广告（可莉纯 jq 版）',
        desc='自动同步自可莉 Zhihu_remove_ads.lpx，纯原生 jq + Map Local 无 JS 引擎开销，含 HTTPDNS/QUIC 配置剥离、直答/回答页/信息流/评论氛围调查净化，合并同路由 jq 管道',
        sources=[KELEE_ZHIHU_LPX_URL],
        parts=[kelee_zhihu_parsed],
    )
    stats['kelee_zhihu_adblock'] = {
        'map_locals': len(kelee_zhihu_parsed['map_locals']),
        'body_rewrites': len(kelee_zhihu_parsed['body_rewrites']),
    }

    # 9. Kelee Weibo Domestic (微博国内版去广告 · 可莉/RuCu6)
    kelee_weibo_lpx = fetch_bytes(KELEE_WEIBO_LPX_URL, headers=SURGE_UA).decode('utf-8-sig')
    kelee_weibo_parsed = parse_loon_lpx(kelee_weibo_lpx, prefix='kelee.weibo')
    if len(kelee_weibo_parsed['scripts']) < 18 or len(kelee_weibo_parsed['map_locals']) < 15:
        raise ValueError(
            f'Kelee Weibo_remove_ads.lpx: unexpectedly few rules '
            f'(scripts={len(kelee_weibo_parsed["scripts"])}, map_local={len(kelee_weibo_parsed["map_locals"])})'
        )

    outputs['modules/kelee-weibo-adblock.sgmodule'] = render_sgmodule(
        name='微博国内版去广告（可莉/RuCu6 版）',
        desc='自动同步自可莉/RuCu6 Weibo_remove_ads.lpx（明文脚本），已修复 Script-Hub 信息流/评论区脚本重名覆盖',
        sources=[KELEE_WEIBO_LPX_URL],
        parts=[kelee_weibo_parsed],
    )
    stats['kelee_weibo_adblock'] = {
        'rules': len(kelee_weibo_parsed['rules']),
        'map_locals': len(kelee_weibo_parsed['map_locals']),
        'scripts': len(kelee_weibo_parsed['scripts']),
    }

    # 10. Kelee Caiyun Weather (彩云天气去广告 · 可莉/RuCu6)
    kelee_caiyun_lpx = fetch_bytes(KELEE_CAIYUN_LPX_URL, headers=SURGE_UA).decode('utf-8-sig')
    kelee_caiyun_parsed = parse_loon_lpx(
        kelee_caiyun_lpx,
        prefix='kelee.caiyun',
        extra_hostnames=['wrapper.cyapi.cn'],
    )
    if len(kelee_caiyun_parsed['rules']) < 3 or len(kelee_caiyun_parsed['scripts']) < 1:
        raise ValueError('Kelee ColorfulClouds_remove_ads.lpx: unexpectedly few rules')

    outputs['modules/kelee-caiyun-adblock.sgmodule'] = render_sgmodule(
        name='彩云天气去广告（可莉/RuCu6 版）',
        desc='自动同步自可莉/RuCu6 ColorfulClouds_remove_ads.lpx（明文脚本 + 3 条广告域名拦截），并补齐上游遗漏的 wrapper.cyapi.cn MITM 主机名',
        sources=[KELEE_CAIYUN_LPX_URL],
        parts=[kelee_caiyun_parsed],
    )
    stats['kelee_caiyun_adblock'] = {
        'rules': len(kelee_caiyun_parsed['rules']),
        'map_locals': len(kelee_caiyun_parsed['map_locals']),
        'scripts': len(kelee_caiyun_parsed['scripts']),
    }

    # 11. ddgksf Weibo International (微博国际版净化 · 墨鱼独立拆分版)
    weibo_full_raw = fetch_bytes(DDGKSF_WEIBO_URL, headers=DEFAULT_UA).decode('utf-8-sig')
    weibo_intl_raw = extract_ddgksf_weibo_intl(weibo_full_raw)
    weibo_intl_parsed = parse_qx_rewrite(weibo_intl_raw, prefix='ddgksf.weibo_intl')
    if len(weibo_intl_parsed['scripts']) < 8 or len(weibo_intl_parsed['map_locals']) < 3:
        raise ValueError(
            f'ddgksf WeiboAds.conf (Intl): unexpectedly few rules '
            f'(scripts={len(weibo_intl_parsed["scripts"])}, map_local={len(weibo_intl_parsed["map_locals"])})'
        )

    outputs['modules/ddgksf-weibo-intl-adblock.sgmodule'] = render_sgmodule(
        name='微博国际版净化（墨鱼独立拆分版）',
        desc='自动同步自 ddgksf2013/WeiboAds.conf 微博国际版专段，与可莉微博国内版解耦，已修复同名脚本覆盖并收窄 MITM 主机名范围',
        sources=[DDGKSF_WEIBO_URL],
        parts=[weibo_intl_parsed],
    )
    stats['ddgksf_weibo_intl_adblock'] = {
        'rules': len(weibo_intl_parsed['rules']),
        'map_locals': len(weibo_intl_parsed['map_locals']),
        'scripts': len(weibo_intl_parsed['scripts']),
        'skipped_lines': len(weibo_intl_parsed['skipped_lines']),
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
