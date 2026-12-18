# Surge AI Rules

Automatically refreshed Surge AI rule mirrors and conservative service subsets for the owner's existing profile. This repository contains no proxy configuration, credentials, or subscription links.

## Sources and attribution

- [Dler Rules: AI Suite](https://github.com/dler-io/Rules/tree/main/Surge/Surge%203/Provider) — `rules/dler.list`; service subsets are extracted from this file. No license was identified in the repository metadata or root on initial inspection.
- [Nexitally ProxyRules: Extra AI](https://github.com/nexitallyy/ProxyRules/blob/main/Extra_AI.list) — `rules/extra.list`. No license was identified in the repository metadata or root on initial inspection.
- [Sukka Ruleset](https://github.com/SukkaW/Surge), AGPL-3.0 — curated AI additions and verified Voice IP rules. See [upstream license](https://github.com/SukkaW/Surge/blob/master/LICENSE). Sukka's ruleset service privacy policy applies to requests made when updating.

`rules/dler.list` and `rules/extra.list` preserve upstream rule lines and order, including IP and process rules. `rules/dler-*.list` are subsets of Dler's list based on a conservative service-owned domain allowlist. The subsets do not identify shared dependencies or all domains belonging to a service; unmatched entries remain in the complete mirror. They are intended for use immediately before the full Dler list with the same policy and matching options. Never infer ownership from an upstream section comment alone.

`report.json` counts exact textual differences, not behavioral differences. The profile retains its higher-priority Claude and Gemini rules.

## Updating

GitHub Actions runs daily at 20:23 UTC and can be run manually. Each update fetches all upstreams, rejects unsupported rule types and suspiciously short files, and writes outputs only after validation succeeds. If a source fails, the workflow fails and leaves the last committed rules intact. To run locally: `python3 scripts/update.py`.

Upstream lists and their licenses remain the responsibility of their respective authors. Rule hosts without explicit licenses require rights review before redistribution.

## Curated rules in use

- `rules/meta-ai.list` contains the Mac owner's previously inline Meta/Muse domains.
- `rules/sukka-ai-additions.list` and `rules/sukka-gemini-additions.list` contain individually reviewed Sukka domain additions; these are curated and do not automatically expand. See [the per-rule audit](docs/sukka-ai-audit.md).
- `rules/openai-voice-ip.list` is regenerated as the exact intersection of Sukka's AI IP CIDRs and [OpenAI's voice IP feed](https://openai.com/chatgpt-voice.json). Non-IP/ASN rules are excluded, and an absent, malformed, or implausibly small feed fails the update. Addresses are shared infrastructure and this IP-only routing can affect other traffic to the same IP.

## Blackmatrix7 archived snapshot

`vendor/blackmatrix7/` contains the exact files used by the Mac profile, captured before the upstream repository disappears. The seven rule files and blank data come from [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script), under the license included in that directory. The separate Zhihu gist is attributed to its author and its license should be checked independently. These archived snapshots are intentionally not automatically overwritten, so an upstream failure cannot delete them.
