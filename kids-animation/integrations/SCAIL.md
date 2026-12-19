# SCAIL integration — Léo & Mia

## Status

- **Repository references and project documentation:** integrated.
- **Léo/Mia character continuity brief:** added at `kids-animation/characters/LEO-MIA-BIBLE.md`.
- **SCAIL inference / model weights / generated shot:** not yet installed or tested.
- **3D render validation:** the existing Blender renderer has not yet been rendered in this environment (Blender is not installed here).

Do not describe the SCAIL integration as production-ready until a real inference and a reviewed video render have passed the quality gates below.

## Official upstream projects

### SCAIL (original project requested)

- Repository: https://github.com/zai-org/SCAIL
- Branch: `master`
- Reviewed revision: `8f94dcd6bed710854232a56304fcfeb04e053752`
- License: Apache-2.0.
- Model: SCAIL-Preview, 14B DiT; preview generation is described around 512p and 5 seconds.
- Uses a reference character image, a driving video, and pose preprocessing/rendering.

### SCAIL-2 (recommended evaluation target)

- Official repository: https://github.com/zai-org/SCAIL-2
- Inference branch: `wan-scail2`
- Model weights: https://huggingface.co/zai-org/SCAIL-2
- License: Apache-2.0.
- Supports end-to-end driving and pose-driven animation, character replacement, multi-reference inputs, and multi-character / animal-driving scenarios described by the authors.
- The official README documents 512p and 704p output modes and a substantial inference stack, including model checkpoints, Wan components, and the SCAIL-Pose preprocessing submodule.

SCAIL-2 is the stronger candidate to evaluate for two recurring characters, but it is a separate repository and model. This project still tracks the original SCAIL repository because that was the explicit upstream requested. Do not silently substitute one codebase for the other.

## How this fits the animation pipeline

SCAIL and SCAIL-2 are video-generation / character-motion systems. They can animate a character reference using visual motion conditioning. They do **not** create a fully rigged Blender character asset, a complete 5–10 minute episode, French dialogue, separate voices, sound design, or guaranteed audio-driven lip-sync on their own.

Recommended pipeline for this project:

1. Use the Léo/Mia character bible as the identity source for all reference images and shots.
2. Prepare clean, separate reference images and masks for Léo and Mia, plus short driving footage with clear staging.
3. Test one short shot per character, then a short two-character interaction; compare identity stability, hands/paws, face, ears/mane, occlusion, motion smoothness, and backgrounds.
4. Use SCAIL-2 only if its multi-character results pass review. Keep SCAIL-1 as a separately documented fallback/benchmark.
5. Build the final 5–10 minute episode from reviewed shots; assign every French line to Léo or Mia, record/generate two consistent voices, then mix dialogue, music, and effects.
6. Keep Blender as an optional 3D scene / compositing path and the existing 2D renderer as a fallback. The current Blender renderer is a procedural stylized prototype, not yet a production-quality rigged-character renderer.

## Runtime and security constraints

- Do not run 14B inference in the lightweight GitHub Actions Python test job.
- SCAIL/SCAIL-2 inference requires separately downloaded large checkpoints and a compatible GPU environment; verify VRAM, disk, throughput, and cost before attempting a long render.
- Keep model weights, voice assets, API keys, access tokens, and generated video artifacts out of Git commits.
- Store any required credentials in an appropriate secret manager or local environment, never in source code or browser local storage.
- Preserve upstream license and notices if source code is copied or modified.

## Acceptance tests before calling it integrated

- [ ] Léo reference preserves lion identity, golden coat, amber mane, muzzle, and proportions.
- [ ] Mia reference preserves rabbit identity, pink palette, and ear shape.
- [ ] Both characters can appear together without identity swaps or duplicated/missing body parts.
- [ ] A short interaction has clear eye-lines, independent acting, plausible contact/occlusion, and stable backgrounds.
- [ ] Motion is smooth and free of severe flicker, warping, or temporal identity drift.
- [ ] French dialogue is assigned to the correct character and mixed clearly with music/effects.
- [ ] Mouth motion is synchronized to the actual voice track where supported; otherwise it is explicitly treated as a limitation.
- [ ] A full 5–10 minute episode is assembled and watched end-to-end before any publication.

## Reproducible upstream checkout

Original SCAIL:

```bash
git clone https://github.com/zai-org/SCAIL.git
cd SCAIL
git checkout 8f94dcd6bed710854232a56304fcfeb04e053752
git submodule update --init --recursive
```

SCAIL-2:

```bash
git clone --branch wan-scail2 https://github.com/zai-org/SCAIL-2.git
cd SCAIL-2
git submodule update --init --recursive
```

Do not download checkpoints or start paid/cloud GPU jobs until the target runtime and budget have been agreed.