# Wealth Factory character voice archive and portability

## Current production safety rule

**Student Hustler remains on the approved Benjamin voice path.** The current cloud workflow restores the approved Benjamin reference audio from the prior Wealth Factory 309 artifact and synthesizes narration with the existing VoxCPM2 pipeline. Do not route production episodes to Naya, Max, Monsieur Frais or Elias yet.

The four new voices are test assets only. Their stable ElevenLabs voice IDs are registered in `config/character-voices.json`; this is metadata registration, not a local voice-model backup.

## Four test voices

| Character | Stable provider voice ID | Provider flow | Production enabled |
|---|---|---|---|
| Naya | `2mKBTbY0l488i1XZBHuM` | `RI2Z8iI6uhKmk0usyPGt` | No |
| Max | `IcwCKufwWtWEBFbnNWbF` | `yDy3JJLb2YgCeL4ki7Zl` | No |
| Monsieur Frais | `33ritDQDbehrbmfcJgxF` | `SgNATt72At4WL2eG4hUA` | No |
| Elias | `MLSP9AmMu35LPluu0Mpu` | `v6nwsYYMoKS98rQA8syz` | No |

## What is and is not backed up

- The character names, voice IDs, generation IDs, flow IDs and reference text are stored in the repository.
- The four reference generations were confirmed completed on 2027-01-01.
- The MP3 sample files are **not yet archived in this repository**.
- The voice model weights are **not exported**. A provider voice ID is only a reference to a voice hosted by that provider; it is not sufficient to reproduce the voice independently.
- Signed preview/download URLs are temporary and must not be treated as durable backups.

## Portability plan

1. Download each original reference MP3 while the generation is accessible.
2. Store the audio files in a durable project-controlled location and record SHA-256 checksums in a manifest.
3. Confirm the licence and cloning/derivative rights for each selected voice. Do not clone a third-party library voice without explicit rights.
4. For an independent local/cloud replacement, obtain sufficiently long, clean, rights-cleared speech for each character. A short demonstration line is not enough for a reliable voice clone.
5. Evaluate a self-hostable TTS/voice-cloning stack separately (for example, an appropriately licensed open model), compare pronunciation, timbre, pacing and French prosody against the references, and retain a reproducible model/configuration.
6. Only after a successful blind listening test and technical QA should a character be marked portable or production-enabled.

## Required safeguards

- Do not remove the Benjamin reference or alter the Student Hustler voice path during this work.
- Do not let test voice IDs override the production voice configuration.
- Do not add ElevenLabs API keys, payment credentials, authentication tokens or signed URLs to Git.
- Keep the four character voices disabled for production until the owner explicitly approves their deployment.
