# Wealth Factory — animation stack

The renderer remains local-first and zero-cost. It does not call paid video-generation APIs.

## What is integrated

- **Cinetic-inspired motion design:** paced visual storytelling, kinetic title entrances, deliberate easing, layered scene composition and restrained camera movement. Upstream project: https://github.com/Leonxlnx/cinetic (MIT). Cinetic Studio is an agent skill and a separate Remotion/Python toolkit; its full Studio bundle is not installed into the production runner.
- **Motion-maxing principles:** denser visual changes, short visual beats, motion accents and explanatory overlays. Reference project: https://github.com/kevinbadi/open-video-edit (MIT). Its talking-head compositor is not copied into this faceless mascot format; only compatible editing principles are adapted.
- **Reanimate as a reference-QA workflow:** when a user supplies a specific reference clip or animation, use https://github.com/NiazMorshed2007/reanimate (MIT) to inspect motion frame by frame and compare timing/easing. It is not a runtime dependency and does not invent a reference when none is supplied.

## Renderer behaviour

- A new visual beat is selected every 2.4 seconds.
- Scene headlines enter with a short cubic ease-out slide.
- Each frame receives a restrained 1.0× to 1.035× virtual-camera push with a small deterministic lateral drift.
- The camera transform preserves the native frame dimensions and does not alter the official Student Hustler mascot asset or subtitle safe area.
- kinetic_motion.py uses Pillow only; no API key, paid service, or external generation model is needed.

## Quality gates

Run `python -m unittest discover -s tests` before rendering. Inspect a frame sheet for subtitle collisions, mascot clipping, excessive camera motion and repeated shot patterns. A reference-matching report from Reanimate is only claimed when an actual reference clip has been supplied and compared.
