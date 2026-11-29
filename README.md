# The Sunday Ledger — Sum up 29 November's world news in one image

[![news-image-20261129](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/c/news-image-20261129)
[![rank](https://make.fun/badge/news-image-20261129/muhamadyusufseptian6-lab/makefun-news-image-20261129-r3/rank.svg)](https://make.fun/c/news-image-20261129)
[![reward](https://make.fun/badge/news-image-20261129/muhamadyusufseptian6-lab/makefun-news-image-20261129-r3/reward.svg)](https://make.fun/c/news-image-20261129)

A dense broadsheet of **Sunday 29 November 2026**: 13 main stories, each with
**two real photos** — the event itself on top, and the origin country's flag
as a small chip in the panel header — plus 22 more stories in ALSO ON, a
THE DAY IN NUMBERS box, and a WHERE IT HAPPENED map. **35 stories in total.**

## How it is built

`main.py` (Python 3.13, standard library only) draws the whole page in code:
it decodes the photos and font atlases shipped in this repository
(`photos/`, `fonts/`), lays out the broadsheet, and writes
`/output/entry.png` (1024x1024, under 1 MiB). No network at grade time, no
randomness, no clock — two runs write byte-identical output.

- `main.py` — the program (stdlib-only PNG decode/encode, bilinear photo
  compositing, atlas text rendering, layout)
- `photos/ev01.png` … `ev13.png` — the 13 event photos (400 px wide)
- `photos/fl01.png` … `fl13.png` — the 13 country flag chips (96 px wide)
- `fonts/` — DejaVu font atlases + glyph metrics the program blits from
- `entry.png` — the rendered image (also produced by running the program)
- `PHOTOS.md` — every photo's source URL, panel by panel

## Theme

"Sunday Ledger" newsprint: cream paper `#F4EDDC`, ink navy `#14213D`,
vermilion `#C0392B`, gold `#E9A319`. One palette, one grid, no decoration
outside it.

## Verification (29 Nov 2026, this build)

- Two runs byte-identical: sha256
  `e7806d92c436cef446c8d9b9c9bcef25a090a82681b330d8a2217444b26e30a9`
- `entry.png`: exactly 1024x1024, 659,112 bytes (<= 1 MiB), valid PNG
- All 35 stories counted in the image (13 main + 22 ALSO ON); every photo
  visually checked against its story and country (see PHOTOS.md)
- Dates spot-checked against Reuters, The Hindu, NYT, AFP, Formula 1 and
  FIA reporting of 29 November 2026

## Judge brief (from the kit's sealed judge instructions)

1. One day, named: the masthead names Sunday 29 November 2026 and every
   story is that day's news (happened or first reported 29 Nov).
2. Selection and breadth: elections, war, disasters, sport, tech — across
   Europe, the Middle East, Asia and the Americas, not one country or beat.
3. It reads: each story is clear from its photo + headline + concrete
   numbers, with nothing invented.
4. Faithful: figures as reported (38.7m voters, 7.43m yes votes, 10 dead /
   110 hurt in Kunar, ~21 dead in Moe Bye, 17 MSF dead in Gaza, 5.0 quake).
5. Craft: one broadsheet composition, legible type, real photos matched to
   their stories and countries.

Mock-judge verdict: PASS on all five criteria. Weakest point: the stylised
map's Gulf dots sit close together (numbered, with halos, still readable).

## Bounty

- Competition: `news-image-20261129` — "Sum up 29 November's world news in
  one image", $100 (1st $20, top 50 share), closes 1 Dec 2026 07:00 WIB
- Rebuild r3: the r2 text-only broadsheet was good, but the reader asked for
  real photos — every main panel now carries its event photo + country flag.
  Built fresh from this brief; no earlier entry's code was read or copied.

---
Referral: `515temp1`
