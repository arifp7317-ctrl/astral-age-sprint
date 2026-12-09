[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/arifp7317-ctrl/astral-age-sprint/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/arifp7317-ctrl/astral-age-sprint/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

# Astral Age Sprint — "The Starlight Pilgrim"

A 60-second vertical pilot for an 80s New Age space-magic fantasy series,
made for the make.fun bounty
[Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).

A hooded traveller crosses a cosmic valley — ringed planet, chrome crystal
fields, a glowing sigil, a rune-carved monolith, an aurora storm, a crystal
orb, and a portal of light — and is remembered by the last shot.

## What is in this repo

- `video.mp4` — the finished video: 1080×1920, 30 fps, H.264 + AAC, 60 s.
- `keyframes.jpg` — the sheet of 8 stills the judge sees, made from
  `video.mp4` with the exact ffmpeg commands from the competition rules.
- `main.py` — the entrypoint: copies `keyframes.jpg` to `/output/entry.png`
  and prints that path (standard library only).
- `tools/generate_video.py` — the program that made the video. Everything
  is drawn procedurally with numpy/PIL (nebula noise, starfields, chrome
  geometry, glowing sigils, a hooded-traveller silhouette) and the soundtrack
  is synthesized from scratch. No borrowed footage, art, music, logos or
  characters. Run it on your own machine:

  ```
  python3 tools/generate_video.py
  ```

## Entry

Free to enter. The judge sees only the 8-still sheet; motion and sound are
not judged, but the video itself must be a real, postable vertical video.
