# Clipo — Commercial product requirements

Status: product target and acceptance criteria. This document does not claim that these capabilities are implemented.
Benchmark: Faceless.video. Commercial ambition: a reliable creator-facing SaaS, not an internal Wealth Factory script.

## Product positioning

Clipo is a French-first faceless-video production platform for creators and small media teams. A customer supplies a topic or source-linked brief, selects a format and visual direction, reviews a script/storyboard, generates a video draft, edits it, and exports it. The first product must deliver reliable production before adding broad automation.

Initial differentiators to validate with users:
- French-first narration and editorial workflow.
- Short-form and long-form production with distinct pacing and layouts.
- Scene-by-scene visual relevance and editable storyboard.
- Transparent production costs and no surprise paid generation.
- Human approval before any channel publication.

Do not market these differentiators as available until the acceptance tests pass.

## Customer journey

1. Landing page: explain supported formats, sample outputs, limitations, rights policy and transparent pricing.
2. Account creation: verified email, secure login, password reset and account deletion.
3. Workspace onboarding: channel/project name, language, audience, niche, brand kit, voice and visual preferences.
4. New video: topic/brief, sources, target audience, format, duration and output profile.
5. Editorial preview: proposed title, hook, script, claim/source mapping and storyboard. Customer can edit and approve before generation.
6. Production: visible stages, estimated resource use, cancellation, retry and clear error messages.
7. Review studio: video preview, scene list, narration, captions, thumbnail and QA report; regenerate or edit individual scenes where supported.
8. Export: download video, subtitles, thumbnail and source/rights dossier.
9. Optional channel connection: explicit OAuth consent and least-privilege scopes. No publishing by default; publishing requires a separate explicit confirmation for the exact video.
10. Billing and usage: plan, invoice history, quotas, usage ledger, cancellation and support.

## Release gates

### Gate A — Production reliability
- Fix the current failing render path and demonstrate successful renders with the approved mascot assets.
- Verify French voice selection, pronunciation, full narration coverage and silence detection.
- Produce technically valid 9:16 Shorts and 16:9 long-form exports.
- Generate scene plan, subtitles, thumbnail/contact sheet, QA report and asset provenance.
- Test repeatability from the same approved brief and pinned dependencies.
- Never label a render successful until the MP4 exists, decodes, passes media checks and has been visually inspected.

### Gate B — Customer-ready editor
- Review/edit script and storyboard before rendering.
- Preview voice and visual direction before spending generation resources.
- Allow per-scene regeneration and clear retry behaviour.
- Show job progress, logs safe for customers, cancellation and recoverable failures.
- Store customer projects and exports with ownership and retention controls.

### Gate C — SaaS foundations
- Multi-tenant data model: every project, asset, job, export and usage event is scoped to an authenticated workspace.
- Enforce authorization server-side; never trust a workspace or user ID supplied by the browser alone.
- Secure authentication, email verification, password reset, session revocation and account deletion.
- Secret management; no API keys in client bundles, logs or repository.
- Rate limits, upload limits, abuse prevention, job isolation, queue concurrency and retry policies.
- Backups, restore tests, monitoring, error tracking and incident response.
- Privacy-by-design: data minimization, clear retention/deletion, export of personal data, processor/vendor register, privacy notice and GDPR workflows.

### Gate D — Monetization
- Start with transparent plans only after real per-video infrastructure costs are measured.
- Meter usage by actual resource consumption (render time, voice generation, storage and any third-party credits), not arbitrary hidden counters.
- Add plan limits, usage warnings, hard caps, overage consent and billing history.
- Integrate a payment provider only after pricing, tax handling, refunds, cancellation and invoice requirements are decided.
- Never let a failed or cancelled job silently consume a customer's paid quota; define and test refund/credit rules.
- Keep a positive gross margin under realistic usage and abuse scenarios.

### Gate E — Legal and trust
- Terms of service, privacy notice, cookie policy where applicable, refund/cancellation terms and support contact.
- Clear customer responsibility and platform policy for uploaded assets, voice rights, likeness rights, music and generated content.
- Asset provenance and licence records for every third-party visual/audio asset.
- No promise of YouTube monetization, views, virality, copyright clearance or exact parity with competitors.
- Explain AI-generated content and customer disclosure responsibilities where platform rules require it.
- Document subprocessors, hosting regions, retention periods and security controls.

## Architecture principles

- Separate product API, web application, job queue, rendering workers, asset storage and billing ledger.
- Keep render workers stateless and isolated; each job receives an immutable, versioned input manifest.
- Store source brief, script, storyboard, asset manifest, narration, captions, output profiles, QA and export hashes as one reproducible job record.
- Use signed, time-limited URLs for private assets and exports.
- Tenant-scoped database policies and server-side authorization are mandatory before inviting external customers.
- Make providers replaceable. Do not hardwire a single paid AI vendor into the product core.
- Keep a free/local rendering path where feasible; show the user the cost and resource requirements before any paid provider is used.

## Commercial validation before public launch

1. Interview at least 10 target creators and document their current workflow, pain points, acceptable turnaround and willingness to pay.
2. Run a closed pilot with 3–5 invited testers using isolated accounts and test data.
3. Measure successful first-video completion, median render time, failure rate, edit time, cost per finished minute, support load and repeat usage.
4. Require a sustained successful-render rate of at least 95% across a representative pilot set before a paid public launch; publish the measurement window and denominator internally.
5. Have each pilot user review output quality, visual relevance, narration, captions and ease of use.
6. Do not launch paid plans until per-customer unit economics, quota enforcement, deletion, backup/restore and payment lifecycle tests are complete.

## Launch stages

- Internal alpha: Wealth Factory only; no customer accounts; private output.
- Closed beta: invited testers, usage caps, feedback channel, no public publishing by default.
- Paid beta: limited plans, measured costs, explicit quota and refund rules, human support.
- Public launch: only after reliability, security, legal and unit-economics gates are signed off.

## Non-negotiable project boundaries

- Wealth Factory is a test customer/project, not the whole Clipo product.
- Léo & Mia remains a separate production project and must not be mixed into Clipo's initial commercial product without a separate product decision.
- No paid APIs, credits, subscriptions or cloud spend without explicit owner approval.
- No automatic public upload or channel publication.
- No marketing claim of Faceless.video equivalence until repeatable benchmark evidence exists.

## Current implementation status

All requirements in this document are target-state criteria. The current repository is not yet a multi-tenant SaaS and must not be represented to customers as production-ready. The immediate engineering priority remains a verified end-to-end video render, followed by the editor and SaaS foundations.
