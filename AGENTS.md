# AGENTS.md — repo rules for world-news-in-one-image-20261204

## What this repo is

A make.fun competition entry (`news-image-20261204`): one image that sums
up the world news of Friday 4 December 2026. The entry is `main.py` plus
`stories.py`, rendered to `entry.png` (1024x1024, at most 1,048,576 bytes).

## Hard rules

- **Only real 4 December 2026 (UTC) news.** A story counts only if it
  happened or was first reported on 4 December 2026 (UTC). Never invent
  news, numbers or quotes. Every story in `stories.py` names its outlet
  and links the original article; AP wire items with no standalone page
  record their wire timestamp in `BUILD_LOG.md` instead.
- **Python 3.13, no network, no files outside the repo.** `main.py`
  reads only `stories.py` in the same directory and the vendored
  `vendor/pillow.whl` and `fonts/` shipped here. It writes only
  `$MAKEFUN_OUTPUT_DIR/entry.png` (default `/output`).
- **Deterministic.** Two runs in the same environment must produce
  byte-identical PNGs. No clock, no randomness, no environment-dependent
  layout. If you change the layout, re-run twice and compare sha256.
- **No text overflow or overlap.** Every string goes through the
  fit-check in `main.py` (three Pillow/FreeType measures, widest wins,
  at least 5% slack). If the guard fires, shorten the text or widen
  the box — never weaken the guard.
- **Pins match stories 1:1.** Map pin N is story N. Region colours in
  `stories.py` (`REGION_COLORS`) are the single source of truth for
  tags, pins and the legend.
- **No personal information, no secrets** in any file in this repo.

## Workflow

- Small, focused changes; one change per commit with a clear message.
- Work on a branch, open a PR, merge after the checks pass.
- After any change to `main.py` or `stories.py`: regenerate twice into
  two directories, `cmp` the PNGs, confirm 1024x1024 and <= 1 MiB,
  and open the image to check for overflow, overlap and pin errors.
- Build transcripts and logs must be genuine: only record runs that
  actually happened, with their real hashes and sizes.
