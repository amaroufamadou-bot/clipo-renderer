# SCAIL — official character-animation integration

This project tracks the official upstream SCAIL implementation as an optional animation backend candidate.

- Official repository: https://github.com/zai-org/SCAIL
- Upstream branch: `master`
- Upstream revision reviewed: `8f94dcd6bed710854232a56304fcfeb04e053752`
- Upstream license: Apache-2.0 (retain the upstream license and notices if source files are later vendored or modified).

## Intended role in this project

SCAIL is an image/video-conditioned character-animation model. Its documented inference flow uses a reference character image, a driving video, and pose preprocessing/rendering. It is a candidate for generating more expressive character motion for original characters such as Léo and Mia.

It is **not** a drop-in replacement for our current renderer, and adding this integration note does not mean SCAIL has been installed, its model weights downloaded, or a render tested.

## Requirements and constraints to verify before enabling it

- The official repository describes SCAIL-Preview as a 14B DiT model and documents preview output around 512p / 5 seconds.
- Model checkpoints are distributed separately from this source repository; inference therefore requires downloading large model weights.
- The documented environment supports Python 3.10–3.12 and requires the repository's own dependencies and pose submodule.
- Real inference will require suitable GPU memory/compute. Do not run it in the existing lightweight GitHub Actions render job.
- SCAIL generates character motion from visual conditioning; it does not, by itself, provide French dialogue, distinct character voices, sound design, or guaranteed audio lip-sync.

## Integration rules

1. Keep SCAIL optional and isolated under the kids-animation pipeline. Do not couple it to Wealth Factory or finance-video workflows.
2. Keep the existing 2D/3D renderer available as a fallback.
3. Do not commit model weights, API keys, access tokens, generated media, or other large/private assets.
4. Before implementation, build a small local proof of concept with an original Léo/Mia reference image and a short licensed driving clip; evaluate identity consistency, motion quality, artifacts, and GPU cost.
5. Preserve upstream attribution and Apache-2.0 notices if any upstream code is copied or modified.

## Upstream setup references

See the official [README](https://github.com/zai-org/SCAIL#readme), [pose instructions](https://github.com/zai-org/SCAIL/blob/master/POSE_INSTRUCTION.md), and [license](https://github.com/zai-org/SCAIL/blob/master/LICENSE).

The upstream repository can be cloned separately with:

```bash
git clone https://github.com/zai-org/SCAIL.git
cd SCAIL
git checkout 8f94dcd6bed710854232a56304fcfeb04e053752
git submodule update --init --recursive
```
