# Léo & Mia — audio starter pack

## What this adds
- Original, gentle sound effects generated locally with Python's standard library.
- A soft garden ambience, balloon bounce, sparkle, whoosh, pop, happy chime and a simple instrumental loop.
- No ElevenLabs/API call, no subscription, no model download and no paid compute.

## Generate
```bash
python kids-animation/audio/generate_kids_sfx.py
```
Files are written to `audio-assets/generated/*.wav`.

## Character voices
The project must use two genuinely distinct French voices, not one voice pitch-shifted:
- **Léo:** warm, friendly masculine French voice, medium-low register, gentle smile, clear diction.
- **Mia:** bright, friendly feminine French voice, higher register, lively but never shrill, clear diction.

No child voice cloning or imitation of a real child. Use licensed synthetic character voices only.
The current GitHub runner does not yet include a verified, licensed French TTS voice model. Therefore this pack does **not** pretend to contain finished dialogue. The voice stage remains optional until a zero-cost model and its redistribution/use licence are verified. Do not call paid voice APIs or consume credits automatically.

## Mixing guidance
- Dialogue is always foreground.
- Keep music approximately 18–24 dB below speech.
- Keep effects brief and soft; avoid startling impacts, alarms, harsh distortion or sudden loudness.
- Use ambience only in quiet gaps and fade it under dialogue.
- Final mouth animation must be driven by each character's actual dialogue timing/audio, not a generic oscillation.

## Suggested cues for “Le ballon pour deux”
| Moment | Sound |
|---|---|
| Garden opening | garden_birds_ambience, very low |
| Ball touches ground | balloon_bounce |
| Léo has an idea | magic_sparkle |
| Passing the ball | gentle_whoosh + balloon_bounce |
| Happy ending | happy_chime |
| Scene transitions | soft_pop, used sparingly |
| Background | gentle_story_music_loop, ducked under dialogue |
