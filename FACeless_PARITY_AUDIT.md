# CLIPO multi-project suite — feature parity audit vs Faceless.so

Audit date: 2026-12-31  
Scope: the Clipo production portfolio across three separate repositories: Wealth Factory (`amaroufamadou-bot/clipo-renderer`), Ranked Arena (`amaroufamadou-bot/ranked-arena-animation`) and Léo & Mia (`maroufamadou19-lab/leo-mia-horror`), compared with Faceless.so public product capabilities.  
Purpose: track functional coverage, not claim product equivalence, monetization readiness, or editorial quality.

Project inventory and separation rules: [PROJECTS.md](PROJECTS.md).

## Scoring method

A capability receives its full weight only when an implemented, usable workflow exists. Partial credit means a limited/local/review-only implementation exists. A planned feature or README statement without a working implementation receives no credit. This is one portfolio-level 100-point score, not the sum of two project scores.

Shared capabilities are counted once. A distinct implementation in a second project can improve coverage only when it adds real capability breadth (for example, an independent local character-voice stack or a separate 2D character-animation renderer) and is backed by source code, a successful workflow, an inspectable artifact and relevant QA. Merely adding a project or repeating a shared feature does not add points.

The score is based on inspected code paths and workflow artifacts. It does not measure UX quality, reliability at scale, voice naturalness, artistic quality, editorial originality, monetization eligibility, or commercial readiness.

| Capability | Weight | Current evidence across the Clipo portfolio | Status | Credit |
|---|---:|---|---|---:|
| Topic discovery and research | 8 | Wealth Factory RSS/Atom Scout, topic classification, freshness/deduplication, HTTPS source extraction, claim-to-source validation, official-source rules and research dossier; no autonomous factual verification | Partial | 7 |
| Script authoring, structuring and validation | 10 | Wealth Factory structured briefs and deterministic source-linked drafting; Clipo Studio now retrieves allowlisted institutional pages, binds reviewed claims to exact source URLs, drafts narration beats, offers three distinct safe hook structures and persists the selected hook. API, claim-traceability and hook regression tests pass. No LLM script generation or autonomous fact-checking | Partial | 8 |
| Voice generation and voice choice | 10 | Two independent local French voice stacks: Wealth Factory VoxCPM2 and Ranked Arena Tiny-Voca with separate narrator M1 and character NM roles (F1 configured for female dialogue in episode 2); pacing/audio checks exist, but no human-validated naturalness benchmark or user-selectable voice library/voice cloning | Partial | 5 |
| Visual generation and scene variety | 10 | Wealth Factory procedural topic-aware motion scenes, image/video assets and scene-level regeneration; Ranked Arena adds a separate procedural 2D character-rig renderer and fight choreography; Léo & Mia adds an independent 2D story-animation renderer for 16:9 children's narratives. Its inspected episode repeats some static compositions and still needs full visual QA. Full cinematic multi-model generation remains absent | Partial | 7 |
| Captions and subtitles | 5 | SRT generation, validation, cue count/hash and export packaging in Wealth Factory; Ranked Arena run #40 also produced an SRT alongside the MP4 | Implemented | 5 |
| Background music and sound design | 5 | Wealth Factory user-provided music import, separate voice/music gain controls, audio reassembly and QA; Ranked Arena includes a configured original synth-pulse bed and dialogue mix; no verified rights-cleared catalog or rich sound-effects editor | Partial | 4 |
| Timeline/editor and scene editing | 10 | Wealth Factory local editor supports scene reordering with subtitle retiming, scene replacement/regeneration, subtitle cue editing, audio mixing, preview and reassembly; CLIPO Studio adds reorderable scene markers and project-specific timeline presets; browser subtitle correction/SRT export is implemented and its parser regression tests pass in the latest 402-test CI run | Partial | 7 |
| Templates and branding | 5 | Separate Wealth Factory identity/mascot and Ranked Arena visual bible/character designs; CLIPO Studio now ships three usable project-specific scene templates (finance explainer, fight episode, immersive story) | Implemented | 5 |
| Series planning and scheduling | 8 | Wealth Factory RSS-driven review-first calendar and ICS; Clipo adds a local SQLite LONG render queue with script hash binding, human pre-approval, planned-date gating, idempotency, worker leases, bounded retries, a render worker and post-render human review. The worker path is tested with a mocked renderer; a successful real MP4 through the worker and hosted scheduling are still unverified | Partial | 5 |
| Automatic publishing | 10 | Wealth Factory has a human-approved, account-connected YouTube PRIVATE staging workflow: exact successful production artifact, named channel-owner approval, 50-point release gate, hash-bound review, OAuth upload and YouTube privacy confirmation. No verified live upload or public/scheduled publication; this is limited partial credit | Partial | 1 |
| Multi-platform output | 5 | Seven Wealth Factory platform-specific packages (video, SRT, captions/metadata and checksums) are generated and covered by `tests/test_platform_export.py`; no direct publishing integrations | Partial | 4 |
| Long-form production | 5 | Wealth Factory SHORT/LONG planning and render path exist, but end-to-end 5–10 minute production still needs validation. Ranked Arena's inspected render is 78.625 seconds vertical, so it does not establish long-form capability | Partial | 3 |
| Natural-language AI editor/agent | 4 | No verified conversational editing agent across either project | Missing | 0 |
| API / hosted service / team workspaces | 5 | CLI/scripts and GitHub Actions across separate repositories; no public authenticated SaaS API, team workspace, or billing | Missing | 0 |
| **Total** | **100** | | | **61 / 100** |

## Current estimate

**61/100 portfolio-level feature coverage** against the selected Faceless.so capability set.

The score is now based on Wealth Factory, Ranked Arena and Léo & Mia. It increased from 54 to 56 when Ranked Arena added a second implemented local voice stack with narrator/character roles (+1) and a separate procedural 2D character-animation pipeline with its own character sheets, choreography and verified render artifact (+1). It was 57 after crediting the human-approved, OAuth-backed YouTube PRIVATE staging workflow as limited partial publishing capability (+1). It is now 58 after three project-specific scene templates (+1) were implemented and passed CI. Browser subtitle cue editing/corrected SRT export is implemented, but its latest functional parser regression test is pending; do not award its +1 until that run passes. The two projects' shared subtitle, GitHub Actions and artifact capabilities are counted only once. The new Clipo Studio scene controls (timing, visual intent, transitions, duplicate/delete) and local music-track preview are implemented and covered by CI, but do not yet earn timeline/music parity points because they are not exported into a verified cloud-rendered MP4.

The source-grounded script-authoring milestone remains credited (+2): the Clipo research endpoint, exact URL-to-claim traceability, three hook structures, cloud persistence and regression tests are implemented. A further +1 is now credited for the local review-gated long-form series queue: script hash binding, planned-date gating, idempotent enqueue, lease recovery, bounded retries, a one-job renderer worker and private human-review state. The worker's renderer is mocked in unit tests and its real MP4 path is not yet verified, so only partial credit is awarded. The current score is 61/100. The hosted Studio deployment remains uncredited until authenticated browser testing and storage-isolation checks pass. This is not a statement that CLIPO is 60% of the quality of Faceless.so.

### Next candidate points — evidence required before credit

| Workstream | Target gain | Evidence required before credit |
|---|---:|---|
| Grounded script authoring | +2 | **Awarded** — research-backed deterministic script drafting, three hooks, claim/source traceability and regression tests |
| Review-gated series queue | +1 | **Awarded** — local LONG queue, script hash, due-date gating, idempotency, leases, bounded retries, worker and human review; real MP4 worker run remains unverified |
| Voice choice and validation | +1 | Selectable local voice profiles, per-project voice continuity, measured pacing and blind human listening review |
| Visual character/scene quality | +1 | Stable character sheets, emotional acting and scene variation confirmed from a full-length MP4 and contact sheet |
| Music and sound design | +1 | Editable music/SFX tracks, synchronized cues, loudness/ducking checks and documented rights provenance; Studio preview is implemented, but render export/ducking remains unverified |
| Timeline/editor | +1 | Working browser editor with persistent scene, subtitle and audio changes that can be exported into a verified render; scene controls are implemented, but export-to-render remains unverified |
| Long-form production | +1 | At least one end-to-end 5–10 minute video with continuous narration, subtitles and full decode QA |
| Hosted Studio/API | +1 | Latest deployed dashboard, browser-tested workflow integration, secure user-scoped persistence and no client-side secrets |

Except for the two rows explicitly marked Awarded, these are target gains, not awarded points. The current score is 61/100; the next milestone is 65/100, requiring four additional verified points. Do not award the long-form point until a real worker MP4 passes full QA. The total must be re-scored only after the evidence exists.

### CLIPO Studio dashboard prototype (31 December 2026)

The earlier `clipo-dashboard-v2` branch and PR #94 are a superseded local-first prototype. PR #95 now provides email/password auth, workspace creation, cloud persistence for projects/briefs/scenes and private media storage. The latest Vercel preview still points to an older commit, not the current PR #95 branch. Deployment of the latest branch is blocked by the Vercel daily deployment quota; the Preview environment also lacks the required server-side `CLIPO_GITHUB_TOKEN`. The deployed auth and media flows have not been manually exercised against the current code. The app still has no verified live cloud-render bridge, multi-track timeline, billing or platform OAuth. No parity points are awarded for code-only implementation; the authenticated browser workflow and storage isolation must pass end-to-end tests first.

## Ranked Arena verification record

Repository: [amaroufamadou-bot/ranked-arena-animation](https://github.com/amaroufamadou-bot/ranked-arena-animation)  
Last completed successful baseline at audit time: [run #40 — successful](https://github.com/amaroufamadou-bot/ranked-arena-animation/actions/runs/52833884302). A newer run #52940888086 is in progress with the canonical Ren/Kai/Mei QA path and a pre-model workflow-contract test.

Verified artifact contents:
- MP4: 78.625 seconds, H.264 video, AAC audio, 1080×1920, 24 fps.
- SRT subtitles and QA report present.
- Three generated character sheets (Ren, Kai and Mei) present and PNG/dimension validation passed.
- Sampled frames show distinct street, dojo and tournament-arena settings, character designs, rank panels and dialogue overlays.
- The QA report describes frame-by-frame 2D fighter choreography. Sampled-frame inspection confirms scene and pose variation, but full playback and human review are still required before release.

This proves a working short-form production path. It does not prove a 5–10 minute long-form workflow, cinematic generative video, flawless character consistency across every frame, or human-approved final quality. The artifact remains a private GitHub Actions artifact; nothing was published to YouTube.

## Next milestone: 65/100

Points are awarded only after a working feature is committed and tested. A render starting, a README claim, or a passing technical proxy does not by itself increase the parity score.

Priority validation gates:
1. **Narration reliability:** Wealth Factory must retain continuous French narration, no inserted scene-boundary gaps, no clipped ending and a deliberate final CTA hold. Ranked Arena must preserve M1/NM/F1 role separation and dialogue synchronization. Listen to the exact rendered MP4 before awarding further voice/audio points.
2. **Long-form production:** complete one native 16:9, 5–10 minute render from brief through MP4, subtitles, thumbnail and QA artifact; inspect the full output before increasing the current 3/5. Ranked Arena's 78.625-second vertical render does not satisfy this gate.
3. **Visual storytelling:** verify semantic scene relevance and motion in Wealth Factory; verify full-body choreography, canonical character consistency, varied framing and detailed environments across the entire Ranked Arena episode. Sampled frames alone are insufficient.
4. **Multi-platform packaging:** the seven Wealth Factory platform-specific packages are implemented and covered by a package-generation test; 4/5 is credited. The fifth point remains reserved for real account-connected publishing or an equivalent verified end-to-end distribution workflow.
5. **Series automation:** distinguish a scheduled topic calendar from a scheduled render queue. Only a working render queue with retry/idempotency and human approval can earn additional credit.
6. **Private YouTube staging:** the gated OAuth upload path is implemented and its policy is regression-tested, but no successful live credential-backed upload has been verified; keep this at 1/10 until that end-to-end proof exists.

The Wealth Factory narration fix is a quality/reliability correction, not an automatic score increase. The Ranked Arena verification adds evidence for the two capabilities listed above; remaining points require new working features and validation.

## Priority path toward 90%

1. **Reliable generation first:** demonstrate repeatable short- and long-form renders in both projects with verified pacing, complete narration, valid captions, visual diversity and human editorial approval.
2. **Real Studio:** host the editor behind authentication, persist projects/assets, support timeline-level edits and safe regeneration, and provide preview/export without mixing project identities.
3. **Script and research workflow:** generate structured scripts and hooks from cited research, with claim-level source traceability and explicit human fact-check gates.
4. **Publishing integrations:** implement OAuth and platform-specific upload/scheduling, starting with YouTube private/unlisted review. Never publish publicly without explicit user authorization.
5. **Series automation:** durable queues, retry/idempotency, scheduling, per-project brand/voice settings, and review/approval gates.
6. **AI editing agent:** translate natural-language edit requests into constrained, previewable timeline operations with undo.
7. **SaaS foundations:** user accounts, workspace isolation, storage, quotas/usage, billing, audit logs, security and operational monitoring.

## Evidence and limits

Wealth Factory repository evidence inspected: `README.md`, `render.py`, `scripts/scene_editor.py`, `scripts/regenerate_scene.py`, `wealth_factory/editorial.py`, `wealth_factory/editorial_quality.py`, `wealth_factory/originality.py`, `wealth_factory/scout.py`, `wealth_factory/research.py`, `wealth_factory/cadence.py`, `scripts/platform_export.py`, `scripts/thumbnail_variants.py`, and `.github/workflows/wealth-factory-cloud.yml`.

Ranked Arena evidence inspected: `README.md`, `VISUAL_BIBLE.md`, `agent .1.md`, `render.py`, `character_sheets.py`, `episode.json`, `episode-2.json`, `.github/workflows/generate-episode.yml`, run #40 artifact and its QA report, SRT and MP4 metadata.

Faceless.so public feature references (checked 2026-12-30):
- https://faceless.so/ — 90+ languages, Studio editing before posting, recurring series and generated videos.
- https://faceless.so/pricing — paid plans from $29/month; scheduling, review/edit before posting and private/unlisted YouTube options.
- https://faceless.so/about — 180+ AI voices, video generation, series autopilot and seven connected platforms.
- https://faceless.so/integrations — YouTube, TikTok, Instagram, X, Facebook, LinkedIn and Threads; REST API, CLI and MCP.
- https://faceless.so/developers/docs/credits-and-limits — generation consumes credits; rendering and publishing are free after generation.
- https://faceless.so/convert/script-to-video

Faceless.so feature/pricing pages can change. This comparison uses the capabilities publicly described at the audit date. A working implementation must be tested before its score is increased.
