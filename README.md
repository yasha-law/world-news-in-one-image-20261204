# The World in One Image — 4 December 2026

[![make.fun · news-image-20261204](https://make.fun/badge/news-image-20261204.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![rank](https://make.fun/badge/news-image-20261204/yasha-law/world-news-in-one-image-20261204/rank.svg)](https://make.fun/bounty/news-image-20261204/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![reward](https://make.fun/badge/news-image-20261204/yasha-law/world-news-in-one-image-20261204/reward.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)

One image that sums up Friday 4 December 2026: 36 verified news stories —
3 headliners, 10 briefs, 23 more in the list — plus a world map with 36
numbered pins, a UTC timeline, the day's headline numbers, and a DATE
CHECK box naming the near-misses that were left out. Every story
happened or was first reported on 4 December 2026 (UTC), and every
number comes from a named outlet. Nothing is invented.

## Run it

```sh
python3 main.py
```

That writes `entry.png` (1024x1024, under 1 MiB) to
`$MAKEFUN_OUTPUT_DIR` (default `/output`). The script is deterministic:
two runs produce byte-identical files. It needs no network and no
installed packages: Pillow is vendored as `vendor/pillow.whl` and the
fonts live in `fonts/`. On a bare Python 3.13 the wheel unpacks itself;
if a system Pillow is present it is only used as a fallback.

## Files

- `main.py` — the renderer (written from scratch for this entry).
- `stories.py` — the 36 stories: title, summary, region, map
  coordinates, source and link, plus the timeline points, headline
  numbers and DATE CHECK list.
- `entry.png` — the finished image.
- `BUILD_LOG.md` — how the 36 were chosen and verified, and the
  build/verification log.

## Sources

Reuters, AP, BBC, Philstar, GMA, TSN, Economic Times, Al Jazeera,
Free Malaysia Today, CoinDesk, Euronews, Rapporteur, BVM Sports,
Annapurna Express, Daily Mail, Formula One History, Asia Today.
Full links live in `stories.py`.

---

Built for the [make.fun](https://make.fun) competition
`news-image-20261204` — "Sum up 4 December's world news in one image".
