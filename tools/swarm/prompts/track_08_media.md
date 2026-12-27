# Crimson Phase 4 — Track 08: Pure-Blood Media, Animated Images & Demuxers

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t08-media` (branch `swarm/t08-media`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t08-media`
- You OWN ONLY: `pkg/media/**`
- NEVER touch any file outside `pkg/media/**`. Keep `caps: []` and zero `unsafe`.

## Mission: Rich Web Media Pipeline in Pure Blood
Read `AGENTS.md` and `pkg/media/src/*`.
1. **Image Decoders:** Multi-frame **animated GIF** decoder (LZW + GCE disposal/transparency/delay), **ICO/CUR** favicon decoder (selecting best resolution PNG/BMP entry), **BMP** & **APNG** frame extractor, and SVG/data-URI helpers.
2. **Container Demuxers:** Pure-Blood **MP4 / ISO-BMFF** box parser (`ftyp`, `moov`, `mvhd`, `trak`, `mdia`, `stbl`, `stsz`/`stco`/`stts`, duration, width/height, codec tags `avc1`/`av01`/`mp4a`/`Opus`), **WebM / EBML / Matroska** header + track/cluster parser, and **WAV / PCM** + **Ogg** page reader.
3. **Playback Controller:** Deterministic `MediaPlayerState` (duration, current_time_ms, paused, muted, volume, buffered ranges, seek, frame selector for `<video>`/`<audio>`).
4. Add 20+ unit tests with synthetic binary container & animated GIF vectors in `pkg/media/src/`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t08-media
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t08-media
blood lint --db /tmp/crimson-t08-media
```
