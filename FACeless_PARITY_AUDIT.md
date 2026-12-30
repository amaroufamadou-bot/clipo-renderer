# CLIPO / Wealth Factory — feature parity audit vs Faceless.so

Audit date: 2026-12-30  
Scope: repository `amaroufamadou-bot/clipo-renderer`, default branch, plus Faceless.so public product pages.  
Purpose: track functional coverage, not claim product equivalence, monetization readiness, or editorial quality.

## Scoring method

A capability receives its full weight only when the repository contains an implemented, usable workflow. Partial credit means a limited/local/review-only implementation exists. A planned feature or a README statement without a working implementation receives no credit. The score is based on inspected code paths, not only on whether a feature is hosted. Manual/review-first workflows earn partial credit where they demonstrably deliver part of the capability. This is a repository-level estimate; it does not measure UX quality, reliability at scale, voice naturalness, or commercial readiness.

| Capability | Weight | Current evidence | Status | Credit |
|---|---:|---|---|---:|
| Topic discovery and research | 8 | RSS/Atom Scout, topic classification, freshness/deduplication, HTTPS source extraction, claim-to-source validation, official-source rules and research dossier; no autonomous factual verification | Partial | 7 |
| Script authoring, structuring and validation | 10 | Structured briefs plus a tested deterministic drafting CLI that creates three hook options and source-linked narration beats from human-reviewed claims; no LLM-authored research or scripts | Partial | 6 |
| Voice generation and voice choice | 10 | VoxCPM2 CPU synthesis, adaptive pitch-preserving pacing and narration checks; no validated naturalness test or user-selectable voice library/voice cloning | Partial | 4 |
| Visual generation and scene variety | 10 | Procedural topic-aware motion scenes, image/video assets and scene-level regeneration in the editor; no equivalent multi-model visual generation service | Partial | 6 |
| Captions and subtitles | 5 | SRT generation, validation, cue count/hash and export packaging | Implemented | 5 |
| Background music and sound design | 5 | User-provided music import, separate voice/music gain controls, audio reassembly and QA; no verified rights-cleared catalog or rich sound-effects editor | Partial | 4 |
| Timeline/editor and scene editing | 10 | Local editor supports scene reordering with subtitle retiming, scene replacement/regeneration, subtitle cue editing, audio mixing, preview and reassembly; not a hosted collaborative Studio | Partial | 7 |
| Templates and branding | 5 | Wealth Factory visual identity, approved mascot poses, branded render styles and three thumbnail concepts; limited reusable template library | Partial | 4 |
| Series planning and scheduling | 8 | RSS-driven review-first calendar, cadence, SQLite history and ICS export; no automated recurring render queue | Partial | 4 |
| Automatic publishing | 10 | Export handoff only; explicitly no platform account connection, upload, or scheduled publication | Missing | 0 |
| Multi-platform output | 5 | Seven platform-specific packages (video, SRT, captions/metadata and checksums) are generated and covered by `tests/test_platform_export.py`; no direct publishing integrations | Partial | 4 |
| Long-form production | 5 | SHORT/LONG planning, narration and render path exist; end-to-end long-form success and pacing still need a successful full render and human review | Partial | 3 |
| Natural-language AI editor/agent | 4 | No verified conversational editing agent | Missing | 0 |
| API / hosted service / team workspaces | 5 | CLI/scripts and GitHub Actions; no public authenticated SaaS API, team workspace, or billing | Missing | 0 |
| **Total** | **100** | | | **54 / 100** |

## Current estimate

**54% repository-level feature coverage** against the selected Faceless.so capability set.

Arithmetic correction: the capability credits in the table sum to 54, not 52. The seven-platform export implementation and its package-level tests justify four of the five multi-platform points; direct publishing remains unimplemented. The first milestone is **60/100 (+6 points)**. This is not a statement that CLIPO is 54% of the quality of Faceless.so. It still lacks AI-generated script/hook authoring, a hosted Studio, direct publishing, a natural-language editing agent, and a multi-user SaaS layer.

## First milestone: 60/100

Points are awarded only after a working feature is committed and tested. A render starting, a README claim, or a passing technical proxy does not by itself increase the parity score.

Priority validation gates:
1. **Narration reliability:** continuous French narration, no inserted scene-boundary gaps, no clipped ending, and a deliberate final CTA hold. Keep the approved narration setting unchanged; verify the exact MP4 and listen to the result before awarding any voice/audio point.
2. **Long-form production:** complete one native 16:9, 5–10 minute render from brief through MP4, subtitles, thumbnail and QA artifact; inspect the full output before increasing the current 3/5.
3. **Visual storytelling:** verify scene-specific motion and semantic relevance across the full episode, not only sampled-frame brightness or palette scores.
4. **Multi-platform packaging:** the seven platform-specific packages are implemented and covered by a package-generation test; 4/5 is now credited. The fifth point remains reserved for real account-connected publishing or an equivalent verified end-to-end distribution workflow.
5. **Series automation:** distinguish a scheduled topic calendar from a scheduled render queue. Only a working render queue with retry/idempotency and human approval can earn additional credit.

The narration fix currently being tested is a quality/reliability correction, not an automatic score increase. The score remains 54 until the validation gates above are evidenced.

## Priority path toward 90%

1. **Reliable generation first:** demonstrate repeatable short- and long-form renders with verified pacing, complete narration, valid captions, visual diversity and human editorial approval.
2. **Real Studio:** host the editor behind authentication, persist projects/assets, support timeline-level edits and safe regeneration, and provide preview/export.
3. **Script and research workflow:** generate structured scripts and hooks from cited research, with claim-level source traceability and explicit human fact-check gates.
4. **Publishing integrations:** implement OAuth and platform-specific upload/scheduling, starting with YouTube private/unlisted review. Never publish publicly without explicit user authorization.
5. **Series automation:** durable queues, retry/idempotency, scheduling, per-channel brand/voice settings, and review/approval gates.
6. **AI editing agent:** translate natural-language edit requests into constrained, previewable timeline operations with undo.
7. **SaaS foundations:** user accounts, workspace isolation, storage, quotas/usage, billing, audit logs, security and operational monitoring.

## Evidence and limits

Repository evidence inspected: `README.md`, `render.py`, `scripts/scene_editor.py`, `scripts/regenerate_scene.py`, `wealth_factory/editorial.py`, `wealth_factory/editorial_quality.py`, `wealth_factory/originality.py`, `wealth_factory/scout.py`, `wealth_factory/research.py`, `wealth_factory/cadence.py`, `scripts/platform_export.py`, `scripts/thumbnail_variants.py`, and `.github/workflows/wealth-factory-cloud.yml`.

Faceless.so public feature references (checked 2026-12-30):
- https://faceless.so/ — 90+ languages, Studio editing before posting, recurring series and generated videos.
- https://faceless.so/pricing — paid plans from $29/month; scheduling, review/edit before posting and private/unlisted YouTube options.
- https://faceless.so/about — 180+ AI voices, video generation, series autopilot and seven connected platforms.
- https://faceless.so/integrations — YouTube, TikTok, Instagram, X, Facebook, LinkedIn and Threads; REST API, CLI and MCP.
- https://faceless.so/developers/docs/credits-and-limits — generation consumes credits; rendering and publishing are free after generation.
- https://faceless.so/convert/script-to-video

Faceless.so feature/pricing pages can change. This comparison uses the capabilities publicly described at the audit date. A working implementation must be tested before its score is increased.
