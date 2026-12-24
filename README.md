# What Stopped Them

For VALORANT and Game Changers coaches: pick the opponent's favourite push and see what real teams did just before it, and what happened next.

Built for the Cloud9 x JetBrains Sky's The Limit Hackathon 2026, on the official GRID match data.

## What runs today

- `make spike` reads one real series and checks the data: positions, ability casts, round winners and the minimap transform. Each passing run is logged in [docs/PROOF.md](docs/PROOF.md).
- `make build` finds pushes on Haven in every valid game and writes pooled counts to `web/public/pooled.json`. The last run read 396 games and 8,137 rounds and found a push in 6,788 of them (2026-12-23).
- `make test` runs 10 tests on the push rules.
- `cd web && npm install && npm run dev` opens the one screen: choose a team, choose one of its most common pushes, see each defender ability cast in the 10 seconds before, with plant rate and round win rate next to the same push with no response.

## The rules, in plain words

- A push arrives when 3 living attackers stand within 22 m of a site centre. Site centres come from valorant-api.com.
- A response is a defender ability cast within 40 m of that site in the 10 seconds before.
- Outcomes: planted on that site, turned back (the group showed up at another site or planted there), or stopped with no plant.
- Rounds are only compared within the same buy type: full buy or not.

## What it does not do

- It does not know where an ability landed. The data gives where the caster stood.
- The counts show what happened next. They do not prove the ability caused it.
- Positions arrive only when something happens in the round, about every 2 seconds per player, so arrival times are grouped in 10 second steps.
- Round paths draw only on a machine that holds the match data. The data is licensed and is not in this repo.
- One map so far. No saved plan page yet. Not deployed yet.

## Data

Clone `cloud9esports/stl-hackathon-2026-grid-starter` next to this folder, or set `STL_DATA_DIR`. Read its licence first. Then:

```
python3 -m venv .venv && .venv/bin/pip install zstandard pillow pytest
make spike && make build && make test
```
