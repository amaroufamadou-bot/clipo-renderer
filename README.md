# Clipo — plateforme de production vidéo

Clipo is the product layer for a French-first faceless-video studio. The root entry point is the Clipo Studio web app; the rendering pipelines below are production engines used by the workspace, not the entire product.

- **Open the app**: root route (PWA-ready local-first alpha).
- **Product architecture and nomenclature**: [docs/CLIPO_PRODUCT_ARCHITECTURE.md](docs/CLIPO_PRODUCT_ARCHITECTURE.md).
- **Product requirements and commercial gates**: [docs/COMMERCIAL_PRODUCT_REQUIREMENTS.md](docs/COMMERCIAL_PRODUCT_REQUIREMENTS.md).
- **Current feature parity audit**: [FACeless_PARITY_AUDIT.md](FACeless_PARITY_AUDIT.md).
- **Product foundation pull request**: https://github.com/amaroufamadou-bot/clipo-renderer/pull/95

## Product status — M1 cloud foundation (branch under review)

The web app now includes email/password sign-up and sign-in, automatic workspace creation, cloud persistence for projects, video briefs and storyboard scenes, and private media uploads with signed previews. The existing browser-local mode remains available when the cloud is not configured. Local media is kept separate from private workspace media.

The cloud integration is being validated on the `clipo-saas-shell` branch and is **not yet merged or promoted to production**. The production alias still points to the repository's main branch. The current implementation does not yet include team invitation/role-management screens, cloud rendering, a multi-track timeline, billing or publishing OAuth. The database's cloud-render RPC deliberately rejects cloud jobs until a secure renderer is connected. Do not market these future capabilities as available.

The Lovable Cloud database has row-level security enabled on all 30 public tables, and both `media` and `artifacts` storage buckets are private. The web client receives only the Supabase URL and publishable key through `/api/config`; no service-role key or GitHub credential is exposed. GitHub Actions remains the renderer; server-side orchestration, quotas, observability and artifact delivery still need implementation and end-to-end tests.

---

# Wealth Factory — GitHub-hosted video production

This repository is the **Wealth Factory production project** within the wider Clipo multi-project portfolio. Clipo also includes **Ranked Arena** and **Léo & Mia** as separate production projects. They share engineering practices only; their brands, characters, scripts, voices and assets stay separate.

- Portfolio registry: [PROJECTS.md](PROJECTS.md)
- Cross-project feature parity audit: [FACeless_PARITY_AUDIT.md](FACeless_PARITY_AUDIT.md)
- CLIPO Studio dashboard: [CLIPO_STUDIO.md](CLIPO_STUDIO.md)
- Workflow reliability audit: [WORKFLOW_RELIABILITY_AUDIT.md](WORKFLOW_RELIABILITY_AUDIT.md)
- Ranked Arena repository: [amaroufamadou-bot/ranked-arena-animation](https://github.com/amaroufamadou-bot/ranked-arena-animation)

Wealth Factory production runs on temporary **GitHub-hosted Actions runners**. The repository prepares, validates, renders and stores review candidates; it does not automatically publish them.

## Cloud production

Workflow: `.github/workflows/wealth-factory-cloud.yml`

1. Add a reviewed JSON episode brief inside the repository (see the mandatory [editorial standard](WEALTH_FACTORY_EDITORIAL_STANDARD.md)).
2. Open **Actions → Wealth Factory cloud production → Run workflow**.
3. Enter the repository-relative path to the brief in `brief_path` (for example, `episodes/my-episode/brief.json`).
4. The runner validates source-linked claims, fact-check and asset-rights declarations, checks originality against archived scripts, and enforces the editorial plan.
5. The runner installs CPU-only PyTorch and VoxCPM2, then synthesizes one continuous French narration on the GitHub-hosted runner. The original VoxCPM2 waveform is preserved: no atempo/time-stretch, pitch change, voice EQ or compression. Only a fixed gain trim is applied to meet the loudness target; no dynamic processing is used. A very quiet sustained ambient bed may sit under the voice; no percussion or transition SFX are added. The measured native speech rate is checked by QA and must also pass human listening review.
6. It renders the MP4, subtitles and metadata, then runs the existing technical and visual-proxy QA.
7. After a successful technical QA, the runner also generates three branded 1280×720 thumbnail concepts from different video frames. Download the artifact from the completed workflow run; it includes the video, subtitles, contact sheet, QA report, research dossier, `editorial-plan.md` and the `thumbnails/` folder.

The runner is temporary; the artifact is retained for 14 days. No local Python, FFmpeg or voice-model installation is required.

## Source-grounded script drafting

Build a first-pass editorial brief from researched sources and claims that have already been written/reviewed by a human:

```bash
python scripts/draft_episode.py --input research-spec.json --output episodes/my-episode/brief.json
```

The input JSON contains `title`, `audience`, `angle`, `cta`, `sources` and `claims`, plus an optional `domain` (finance, business, technology, history, sports, education, science, health, law, gaming, culture or travel). `pillar` is optional and defaults to `general`. Each claim needs an ID, exact claim wording and one or more IDs from `sources`. The drafter produces three hook alternatives and source-linked narration beats, while preserving the supplied claim wording. It attaches a domain profile with editorial focus, source priorities, visual vocabulary and human-review checks; the profile adapts planning, not the underlying renderer into a domain-specific expert. It is deterministic template-based drafting, **not an LLM and not autonomous research or fact-checking**. Health and legal topics require particularly careful qualified human review; no profile replaces professional advice. The output is checked by the existing brief validator; scripts shorter than the minimum are blocked. Human fact-check, originality review, editorial completion and release approval remain mandatory.

## Research Scout and series calendar

The RSS/Atom Scout stores source-linked topic candidates in a local SQLite database. Configure explicitly approved HTTPS feed domains in `config/editorial-feeds.json`, then run:

```bash
python -m wealth_factory.scout --config config/editorial-feeds.json --db data/wealth_factory.sqlite3
```

Create a dated review-first series calendar directly from candidates classified by the Scout:

```bash
python scripts/run_series.py \
  --db data/wealth_factory.sqlite3 \
  --start-date 2027-01-01 \
  --episodes 10 \
  --cadence-days 2 \
  --output-dir out/series
```

This writes `series-plan.json` and `series-calendar.md`. The planner deduplicates titles, diversifies adjacent editorial pillars and alternates SHORT/LONG formats. It does not fact-check candidates, render episodes, reserve platform slots or publish. Human editorial review and source verification remain mandatory. Optionally pass `--existing-titles prior-titles.json` (a JSON array of strings) to suppress topics already covered.

## Calendrier éditorial automatisé

Le workflow GitHub Actions **Wealth Factory scheduled series planner** peut être lancé manuellement ou chaque lundi à 07:00 UTC. Il actualise Scout, sélectionne jusqu'à trois sujets distincts à partir de l'historique SQLite, puis produit un calendrier JSON, Markdown et iCalendar (series-calendar.ics) importable dans Google Calendar, Apple Calendar ou Outlook.

Commande locale : `python scripts/run_series.py --db data/wealth_factory.sqlite3 --start-date 2027-01-01 --episodes 3 --cadence-days 2 --output-dir out/series`

L'historique persiste les sujets planifiés pour empêcher leur réutilisation dans les calendriers suivants. Les événements ICS sont des journées entières marquées comme provisoires ; ils ne réservent aucun créneau sur YouTube ou un réseau social. Le workflow ne lance aucun rendu, ne programme aucune publication et ne publie rien. Chaque sujet reste à vérifier et à approuver humainement.

## Scene-level editing

A rendered episode keeps a stable scene manifest with scene IDs, narration fingerprints, source visuals, voice files and rendered clips.

Recreate a topic-specific Wealth Factory animated scene from its narration:

```bash
python scripts/regenerate_scene.py \
  --work-dir work/<episode-folder> \
  --scene scene-003 \
  --semantic
```

Or provide a replacement PNG/JPG/WebP:

```bash
python scripts/regenerate_scene.py \
  --work-dir work/<episode-folder> \
  --scene scene-003 \
  --visual /path/to/replacement.png
```

Semantic mode reuses the scene's existing voice and narration, invokes the native topic-aware motion-scene compositor, then extracts a poster frame for the editable manifest. Visual mode animates a replacement image. Both modes reassemble the full MP4 with original transitions, subtitles and music, preserve the original clip as `scene-003-original-clip.mp4`, and run mandatory QA. Human review of relevance, rights and final presentation remains required; the command never publishes.

### Browser-based scene editor

After downloading and extracting an episode artifact, open a local scene editor:

```bash
python scripts/scene_editor.py --work-dir /path/to/extracted/episode --port 8765
```

Open `http://127.0.0.1:8765` on the same computer. The page lists every scene, its narration, duration and current visual. Each scene can be regenerated with the native semantic animation or with a replacement PNG/JPG/WebP image (20 MB maximum). The editor previews the current episode and refreshed scenes, validates the selected scene ID, restricts asset paths and file types, and runs the mandatory QA after reassembly. It binds only to loopback; it is not exposed as a public service. Human review remains mandatory and nothing is published.

### Browser-based platform delivery

The local scene editor also prepares review-only handoff packages. Enter the final title, platform caption, optional hashtags and disclosure in the **Préparer les exports multiplateformes** panel. It creates separate YouTube Shorts, TikTok and Instagram Reels folders, including the MP4, SRT captions and platform-specific metadata, then offers one ZIP download. This is a packaging step only: no account authentication, upload, scheduling or publication occurs. The package is marked `NOT_UPLOADED` and requires human review.

## Mandatory editorial gate

Every new brief must specify:
- a distinct editorial format and a precise viewer promise;
- how the episode differs from previous published videos;
- a narrative arc from hook through context, explanation and example to CTA;
- at least two meaningful retention devices;
- visual storytelling, source display/citation plan, and financial assumptions, fees, risks and limits;
- French narration direction, consistent “Wealth Factory” pronunciation, continuous narration and silence checks, and music/SFX rights review.

The preparation step writes an `editorial-plan.md` alongside the render input and research dossier. Missing or malformed editorial plans block rendering.

The checks validate the presence of editorial decisions; they do not prove that the declarations are true. Human fact-check, originality review, rights review and full-video inspection remain mandatory.

## Technical quality gate

The verifier checks MP4 integrity and full decode, codecs, resolution, frame rate and duration, sampled-frame detail, dark/clipped frames, palette resemblance, scene diversity, subtitle timing, metadata alignment and audio loudness/true-peak proxies. The weighted threshold is 78/100, with hard gates.

A technical PASS is not proof of factual accuracy, originality, artistic quality or monetization eligibility. REVIEW and FAIL outputs are blocked from release.

## Final human release review

Use the [50-point release review checklist](RELEASE_REVIEW_CHECKLIST.md) after technical QA. The guarded private-staging path now requires a structured JSON review containing all 50 numbered items (PASS, FIX or N/A with a reason); FIX blocks release and critical rights, factuality, technical and publication checks cannot be N/A. The exact MP4 SHA-256, named reviewer, timezone-aware review timestamp, completed fact-check, originality review, asset/music rights evidence and audio continuity/silence checks are validated again by the package builder and uploader. It is an internal quality-control aid, not a guarantee of monetization or platform acceptance.

## Publication safeguards

A successful render is never permission to publish. The existing policy requires human review, complete release clearance and exact-video/metadata hash approval. The optional YouTube path is private staging only; there is no automatic public or unlisted publication.

See [PUBLICATION_POLICY.md](PUBLICATION_POLICY.md) and [WEALTH_FACTORY_EDITORIAL_STANDARD.md](WEALTH_FACTORY_EDITORIAL_STANDARD.md).

## Thumbnail variant generator

Create three review-only 16:9 thumbnail concepts from different frames of a rendered episode. Supply one title (reused across three layouts) or repeat `--title` three times to compare title alternatives:

```bash
python scripts/thumbnail_variants.py \
  --video work/<episode>/clipo-video.mp4 \
  --output-dir work/<episode>/thumbnails \
  --title "Construis ton filet de sécurité" \
  --title "Le budget qui te protège" \
  --title "Prépare-toi aux imprévus"
```

The cloud workflow runs this generator automatically after a successful render. To customize the three title options, add `thumbnail_titles` (an array of one to three strings, each no longer than 100 characters) to the episode brief; without it, the episode title is reused. The generator uses the approved transparent Wealth Factory mascot, extracts three different video frames, applies the navy/orange identity, and exports 1280×720 JPEG variants plus a JSON manifest with source/video hashes. It refuses to overwrite a non-empty output directory and marks every variant for human review. It does not upload or publish thumbnails. Inspect mascot identity, crop, mobile readability and title accuracy before use.

## Multi-platform export packages

After a video passes technical QA and human review, create separate handoff folders for YouTube Shorts, TikTok, Instagram Reels, Facebook Reels, Pinterest, Snapchat Spotlight and LinkedIn:

```bash
python scripts/platform_export.py \
  --video work/<episode>/clipo-video.mp4 \
  --subtitles work/<episode>/subtitles.srt \
  --output work/<episode>/platform-exports \
  --title "Titre de la vidéo" \
  --caption "Texte de présentation relu" \
  --hashtag finance --hashtag budget \
  --disclosure "Contenu éducatif."
```

Each folder contains the MP4, SRT captions, platform-specific caption/description text and JSON handoff metadata with a source-video SHA-256. The exporter checks that the video is portrait, at least 720×1280, H.264, and contains both audio and video. It refuses to overwrite a non-empty export folder. These are compatibility-oriented handoff packages, not guarantees of acceptance by a platform; confirm current platform rules and disclosure requirements before upload.

The exporter does not connect to platform accounts, upload, schedule, or publish. All packages are marked `NOT_UPLOADED` and require human review.

## Costs and limitations

- The Wealth Factory cloud renderer uses VoxCPM2 for French narration on the GitHub-hosted runner; it does not use Piper and does not consume paid AI-video generation credits.
- GitHub Actions quotas, concurrency, storage and artifact retention still apply.
- VoxCPM2 model/package resolution and approved asset lookups require outbound internet during the run.
- The renderer is procedural 2D motion design, not cinematic text-to-video generation.
- Weekly Scout-driven editorial calendar generation with persistent topic history and ICS export is available. Scheduled batch rendering and public platform publishing are not enabled.

## Product parity tracking

See [PROJECTS.md](PROJECTS.md) for the two-project Clipo portfolio and [FACeless_PARITY_AUDIT.md](FACeless_PARITY_AUDIT.md) for the cross-project evidence-based feature comparison, scoring method and prioritized roadmap toward 90% capability coverage. The score is a portfolio-level estimate, not a quality or commercial-readiness certification.

## Source-grounded script draft builder

Create a first editorial brief from a JSON research specification containing reviewed claims and their source IDs:

```bash
python scripts/draft_episode.py --input research-spec.json --output work/draft-brief.json
```

The input may include `format` set to `EXPLAINER`, `CASE_STUDY`, `COMPARISON`, `MYTH_VS_REALITY`, `DEEP_DIVE`, `DOCUMENTARY` or `EXPERIMENT`. Each format has its own narrative arc and retention-device plan. The builder returns three non-factual hook options, source-linked narration beats, visual-direction prompts and a format-specific editorial plan. When compiled, a source-grounded episode also exports `editorial-plan.md` and `visual-directions.md`; the compiler applies the editorial quality gate before producing these documents. Claim wording is preserved from the supplied research; this is a deterministic drafting aid, not an LLM, autonomous researcher or fact-checker. A human must verify every claim and complete the editorial and release reviews before rendering or publication.
