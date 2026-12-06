[![make.fun · u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/0xsolsepatu/today-news-one-image-20261206/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1/0xsolsepatu/today-news-one-image-20261206/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1)

# The World in One Page — Sunday 6 December 2026

A program that writes one PNG image (`/output/entry.png`, 1024×1024, ≤1 MiB):
a newspaper-style front page summing up the world news of Sunday 6 December
2026 — one lead story (Bitcoin's crash below $50,000) plus eight smaller
stories from five continents, each naming its source and the date.

## How to run

```sh
python3 main.py
```

Writes `output/entry.png` locally (or `/output/entry.png` when `/output`
exists, as in the make.fun sandbox). No network is used; all news is embedded
in `main.py`, and the program uses only the Python standard library: it ships
its own PNG encoder, TrueType parser and glyph rasterizer, and reads the
Liberation fonts in `fonts/` from the repository. That is deliberate — the
grading sandbox is a bare python:3.13-slim image with no imaging library and
no system fonts, and vendoring a third-party imaging library would also
break the entry's authored-lines share.

## Stories (all verified against live sources on 6 Dec 2026)

| # | Story | Source |
|---|-------|--------|
| 1 (lead) | Bitcoin still below $50,000 after its worst week since 2022 | Finnhub / Wall Street Journal |
| 2 | Eight killed as gunmen storm Reko Diq mine, Pakistan | CNN / Reuters |
| 3 | 26 killed in Fujian tunnel fire, China | CCTV via Reuters / Xinhua |
| 4 | US F-16 down near Hormuz; pilot rescued by drone boat | CNN / US Central Command |
| 5 | Modi closes police chiefs' meet in Tirupati, India | Press Information Bureau |
| 6 | US jobs stall: 6,000 lost in November | Bureau of Labor Statistics via WSJ |
| 7 | Chess: Game 10 today as Sindarov holds the lead | Chess.com / FIDE |
| 8 | Trump names Waltz as press secretary | Truth Social via AP |
| 9 | Bali forum showcases a $194bn pipeline | Caixin / Media OutReach |

Event days are stated honestly in the text ("on Friday", "on Saturday",
"today") — this is a Sunday paper summing up the weekend as reported by
6 December 2026.

## Checks

```sh
node kit/cli/makefun.mjs check --kit kit --repo . --worktree
python3 main.py && python3 main.py   # two runs must be byte-identical
```

## Vendored third-party files

- `fonts/Liberation*.ttf` — Liberation fonts (SIL Open Font License 1.1).
  Binary files; they carry no counted lines.

The kit (`kit/`, downloaded from make.fun) is intentionally NOT committed:
its bundled CLI alone is ~394,000 lines, which would swamp the entry's own
code in the authored-lines share. Download it separately to run `makefun check`.
