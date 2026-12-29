# Wealth Factory / Clipo — Faceless.video parity programme

## Objective

Evolve Clipo from a collection of render workflows into a reliable, free-first faceless-video production system. The benchmark is the publicly documented Faceless.video workflow: script or story brief, selectable narration and visual direction, scene-level visuals, timed captions, assembled video, review/edit, and recurring production. This is a capability benchmark, not a claim that the products are already equivalent.

## Non-negotiable constraints

- Wealth Factory remains separate from Léo & Mia.
- No paid generation credits, subscriptions, or paid APIs without explicit approval.
- No public or unlisted YouTube upload by default. Rendering and review artifacts are private; publication remains a separately authorized action.
- Do not use unlicensed stock, generated assets with unclear commercial rights, copied scripts, or fabricated facts.
- Do not bypass the approved Student Hustler mascot policy. If official assets are unavailable, fail clearly; never draw a replacement mascot.
- A green technical QA result is not proof of editorial quality, factual accuracy, rights clearance, or monetization eligibility.
- Preserve the source dossier, script, scene plan, subtitles, thumbnail, QA report and exact rendered MP4 hash with every candidate.

## Benchmark capabilities

| Capability | Required Clipo behaviour | Acceptance evidence |
|---|---|---|
| Topic and format planning | Produce a differentiated idea, viewer promise, format, title and hook; detect overlap with published/archive scripts | Topic record, originality report, human approval |
| Script production | French-first script with narrative arc, examples, retention devices, CTA and claim-to-source mapping | Script plus source dossier; word/time target validation |
| Storyboard | Split narration into semantic scenes, not arbitrary equal text chunks | Scene JSON with narration span, intent, visual prompt/asset, transition and duration |
| Visual sourcing | Prefer original motion graphics and rights-cleared imagery; scene must illustrate the current spoken idea | Asset manifest with source, creator, licence, commercial-use status and attribution |
| Narration | Natural French voice, pronunciation dictionary, per-scene WAVs, continuous coverage and no unintended gaps | Voice preview, pronunciation checks, waveform/silence report |
| Captions | Word- or phrase-timed captions with safe areas and consistent typography | SRT/ASS plus subtitle timing and overlap tests |
| Editing | Scene-level motion, controlled transitions, music ducking, restrained SFX, consistent channel identity | Rendered MP4 and contact sheet |
| Formats | 9:16 Shorts and 16:9 long-form, with separate duration/QA profiles | Both formats pass their own technical profile |
| Quality assurance | Technical, audio, visual, subtitle, scene relevance, continuity and metadata checks | Machine QA report plus human review checklist |
| Series operations | Maintain topic backlog, avoid repetition, generate drafts on a schedule, pause/resume safely | Durable queue and run history; no unattended publishing |
| Release | Export candidate, review, approve exact MP4 hash, then optional private staging | Exact-file approval record; public publish remains separately authorized |

## Current verified repository state (2026-12-29)

- main contains separate Wealth Factory cloud, autonomous, and long-form workflow files.
- README.md documents the current cloud renderer as procedural 2D motion design and explicitly says automated topic discovery, persistent topic state, scheduled batch production and public platform publishing are not part of the manual workflow.
- wealth-factory-long-form.yml is present, but currently checks out the wealth-factory-english branch rather than main; its branch and asset dependencies must be reconciled before treating it as the production long-form path.
- The main branch render.py still contains a draw_person() legacy-mascot hard stop. The approved episode render on 2026-12-29 passed brief preparation, dependency setup, French Piper download, preflight and all 145 unit tests, then failed at render time when a scene called that disabled legacy function. No usable MP4 was verified. The artifact wealth-factory-2-1 contains the diagnostic outputs; it is not a finished video.
- The current main cloud render is configured for a short-form renderer (20–75 seconds) and a 9:16 QA profile. It is not yet a unified Shorts + long-form engine.
- The main branch tree did not expose the approved mascot asset pack under assets/; the long-form workflow expects an official asset ZIP there. Confirm asset availability and branch provenance before modifying mascot rendering.

## Implementation sequence

### Phase 0 — Stabilize the baseline
1. Reconcile branch selection: choose one production branch and remove stale English/branch-specific assumptions.
2. Make preflight validate every required file and voice model before rendering.
3. Add a renderer smoke test that exercises all scene motifs and fails before cloud rendering if an approved asset is missing.
4. Fix the mascot integration using only the supplied official transparent HD pose assets.
5. Ensure the French voice model selected by the workflow is the same model the renderer actually loads.
6. Re-run the failing episode and inspect the actual MP4, not only a green Actions status.

### Phase 1 — Scene-first production
1. Introduce a versioned scene-plan schema: scene ID, narration text, start/end, visual type, asset reference, motion, transition, caption emphasis and audio cue.
2. Build the storyboard from semantic script units and map each claim/example to a visual.
3. Add deterministic fallbacks (charts, diagrams, typography, timelines) when a relevant licensed photo/video cannot be found.
4. Generate per-scene narration and word/phrase timestamps; assemble the full narration track without gaps.
5. Add music ducking and sparse transitions, with a voice-first mix.

### Phase 2 — Two output profiles
1. Keep Shorts at 1080x1920, 30 fps.
2. Keep long-form at 1920x1080, 30 fps, 5–10 minutes (or a brief-specific approved duration).
3. Give each profile its own subtitle safe area, pacing, QA thresholds, metadata and thumbnail requirements.
4. Do not force the Shorts scene grammar, mascot placement or camera movement into long-form.

### Phase 3 — Editorial and operations automation
1. Build a persistent topic backlog with source freshness, duplicate detection and channel pillar.
2. Draft scripts and storyboards only from source-linked briefs; label all claims requiring human verification.
3. Create review-ready batches and recurring schedules that stop at the review gate.
4. Add performance feedback from YouTube Analytics to inform topics, hooks and pacing; do not optimize for views at the expense of accuracy or viewer value.

### Phase 4 — Benchmark and release
1. Use the same approved script to create one Clipo Short and one Clipo long-form sample.
2. Score each against the capability table above and a human rubric: scene relevance, pacing, narration, originality, legibility, visual consistency and factual integrity.
3. Compare output quality and operator effort with a real Faceless.video export only if the user supplies/authorizes that account and the exact credit cost is confirmed first.
4. Claim parity only for capabilities demonstrated by working exports and repeatable tests.

## Definition of done

Clipo is considered materially closer to Faceless.video only when it can repeatedly produce both a Short and a long-form review candidate from a source-linked brief, with semantically relevant scenes, continuous natural French narration, timed captions, rights records, passing technical QA, and a complete human-review package — without paid services and without publishing automatically.
