# CLIPO — project registry

CLIPO is the user's multi-project video-production workspace. The projects share engineering patterns and quality-control principles, but remain separate in branding, assets, scripts, characters, voice casting and publication identity.

## Active projects

### 1. Wealth Factory

- Repository: [amaroufamadou-bot/clipo-renderer](https://github.com/amaroufamadou-bot/clipo-renderer)
- Scope: French finance, business and entrepreneurship videos.
- Production: GitHub Actions cloud renderer; CPU-only VoxCPM2 French narration; procedural editorial motion scenes; subtitles, contact sheets, QA reports and thumbnail variants.
- Editing: local browser-based scene editor with scene regeneration, subtitle editing, audio mixing and MP4 reassembly.
- Distribution: seven platform-specific review/export packages are implemented. They are handoff packages only; there is no automatic upload or scheduling.
- Project instructions: [VIDEO_CREATION.md](VIDEO_CREATION.md), [WEALTH_FACTORY_EDITORIAL_STANDARD.md](WEALTH_FACTORY_EDITORIAL_STANDARD.md), [PUBLICATION_POLICY.md](PUBLICATION_POLICY.md).

### 2. Ranked Arena — Bruce-Lee-inspired martial-arts animation

- Repository: [amaroufamadou-bot/ranked-arena-animation](https://github.com/amaroufamadou-bot/ranked-arena-animation) (separate private repository).
- Scope: original French-language 2D martial-arts story series. The lead is a fictional Bruce-Lee-inspired fighter, not a depiction or voice clone of Bruce Lee.
- Story canon: hero starts at rank 8,000,000,000; Kai is rank 5,000,000; Mei is rank 4,000; long-term objective is rank 1.
- Visual identity: 2D cartoon, thick clean outlines, stylized slim fighters with expressive faces, stable hair/outfits/proportions, detailed dojo/street/arena environments, varied camera framing, readable rank plates and subtitles. Fight actions should show purposeful body movement, not a still-image zoom or slideshow.
- Production: dedicated Python/Pillow 2D rig renderer and GitHub Actions workflow. The workflow generates and validates model sheets for Bruce-inspired, Kai and Mei, then outputs MP4, SRT and QA report as a private artifact.
- Voice roster: local Tiny-Voca French narrator M1 (0.93), Bruce character voice NM (0.96), and female character voice F1 (0.96). Do not clone Bruce Lee's actual voice.
- Project instructions: [README.md](https://github.com/amaroufamadou-bot/ranked-arena-animation/blob/main/README.md), [VISUAL_BIBLE.md](https://github.com/amaroufamadou-bot/ranked-arena-animation/blob/main/VISUAL_BIBLE.md), [agent .1.md](https://github.com/amaroufamadou-bot/ranked-arena-animation/blob/main/agent%20.1.md).

## Verified Ranked Arena evidence

Latest inspected workflow at registry update: [run #40 — successful](https://github.com/amaroufamadou-bot/ranked-arena-animation/actions/runs/52833884302).

- Private artifact: `ranked-arena-episode` (artifact ID `18277266114`).
- MP4: 78.625 seconds, H.264 video, AAC audio, 1080×1920, 24 fps.
- SRT subtitles and QA report were present.
- Three generated character model sheets were present and passed the workflow's PNG/dimension validation.
- Sampled frames showed multiple environments (street, dojo and tournament arena), character dialogue overlays and distinct character designs.
- This is evidence of a working short-form production path. It is not proof of a 5–10 minute long-form workflow, cinematic generative video, full artistic consistency across every frame, or human-approved final quality. Full playback and audio listening remain required before release.

### 3. Léo & Mia — children's animated stories

- Repository: [maroufamadou19-lab/leo-mia-horror](https://github.com/maroufamadou19-lab/leo-mia-horror) (separate private repository).
- Scope: French-language stories for children aged 2–5, including gentle mysteries, adventures, learning and friendship.
- Production: independent procedural 2D renderer, GitHub Actions, 16:9 1920×1080 at 24 fps, five-minute episode target, MP4 plus thumbnail and editorial description. No paid generation API or rented GPU.
- Narration: approved French female storyteller MP3 supplied to the workflow; no forced Naomi voice. Continuous narration is mandatory, with a preflight check for short tracks and long silences.
- Editorial controls: original story progression, age suitability, child safety, reassuring resolution, visual storytelling, music/audio rights and full human review.
- Project instructions: [README.md](https://github.com/maroufamadou19-lab/leo-mia-horror/blob/main/README.md), [EDITORIAL_STANDARD.md](https://github.com/maroufamadou19-lab/leo-mia-horror/blob/main/EDITORIAL_STANDARD.md).
- Verification: run [#52521374973](https://github.com/maroufamadou19-lab/leo-mia-horror/actions/runs/52521374973) generated a 300-second 1920×1080 H.264/AAC artifact. Inspection found a 78.8-second silent tail; the preflight detector has since been corrected and regression-tested, but a new clean render is still required.

## Shared engineering principles

The projects may share:
- GitHub Actions orchestration and artifact handling;
- Python/FFmpeg processing patterns;
- deterministic episode inputs and repeatable render steps;
- subtitle generation and technical media validation;
- private draft artifacts and human release approval.

These are shared engineering patterns, not shared creative assets.

## Strict project separation

- Never place Wealth Factory branding, mascot, scripts, narration or assets in Ranked Arena.
- Never place Ranked Arena characters, fight scenes, story, voice casting or visual bible in Wealth Factory.
- Reuse proven code techniques only after checking dependencies and testing them in the target repository.
- Keep each project's own production instructions authoritative.
- Use GitHub repositories and GitHub Actions with a €0 target; do not silently use paid or credit-based generation services.
- A successful workflow is not permission to publish. Nothing is uploaded or made public without explicit user authorization.

## How portfolio coverage is scored

The Faceless.so comparison is a single 100-point capability score for the Clipo portfolio, not two scores added together.

- Count a platform capability once when it is shared by the two projects.
- A genuinely distinct, implemented project-specific capability may improve partial coverage of a category (for example, a second local voice stack or a separate 2D character-animation renderer).
- Do not award points merely because a project exists, a feature is described in documentation, or a workflow starts.
- Require source-code evidence, a successful workflow, an inspectable artifact and relevant QA before increasing a score.
- Keep quality, voice naturalness, editorial originality, long-form readiness and commercial readiness separate from feature coverage.


## CLIPO Studio reliability updates

- Browser workspace state is recovered safely when local storage contains malformed or partial JSON; imported media remains in IndexedDB.
- Subtitle edits are validated for timestamp order, overlaps and empty cues before SRT export. The serializer emits real SRT line breaks and has a dedicated regression test.
- Local storage write failures are surfaced to the reviewer instead of silently appearing as successful saves.

- CLIPO Studio now supports versioned JSON backup/restore for workspace settings (notes, checklist, scene markers and subtitle edits). Restoring does not overwrite the browser's media library; imported media blobs remain local in IndexedDB.
