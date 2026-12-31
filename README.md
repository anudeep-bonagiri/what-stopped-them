# What Stopped Them

For VALORANT and Game Changers coaches: pick the opponent's favourite push and see what real teams did just before it, and what happened next.

Live page: https://anudeepb.tech/hackathon/cloud9 (it loaded on 2026-12-31). It shows the pooled counts. A team's own rounds draw only on a machine that holds the match data.

Built for the Cloud9 x JetBrains Sky's The Limit Hackathon 2026, on the official GRID match data. It is a student project, not made or endorsed by Cloud9, JetBrains, GRID or Riot Games.

Licence: MIT, see [LICENSE](LICENSE). The licence covers the code. The GRID match data has its own terms and is not in this repo.

## Try it without the match data

You need Python 3, Node and make. Tested on Python 3.13 and Node 24 on macOS. This block sets up, runs the tests and builds the page:

```
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
make test
npm --prefix web ci
npm --prefix web run build
```

The built page is in `web/dist`. Run `npm --prefix web run preview` to open it. It shows the pooled counts from the last build, which are in the repo as `web/public/pooled.json`. Round paths are not connected without the data, and the page says so.

`make build`, `make spike`, `make pushcheck` and `sh scripts/facts.sh` need the match data. Without it `make build` stops with one line that says the data is missing. See "With the match data" at the end.

## What runs today

- `make spike` reads one real series and checks the data: positions, ability casts, round winners and the minimap transform. Each passing run is logged in [docs/PROOF.md](docs/PROOF.md).
- `make build` finds pushes on Haven in every valid game and writes pooled counts to `web/public/pooled.json`. The last run read 396 games and 8,137 rounds and found a push in 6,788 of them (2026-12-31). It takes about a minute. If any match file cannot be read it stops with one line and leaves the old counts alone.
- The same command prints the fair test: each defender response against no response, with the gap in attacker round wins and in plants, a 95% range and a verdict. The last run used 3,243 fair rounds and gave 4 responses that held up, 13 that only cut plants, 1 that went worse and 14 with no clear effect. 379 more had too few rounds to tell.
- `make test` runs 35 tests on the push rules, the fair test, the facts script and the SQL recount.
- `sh scripts/facts.sh` prints every number in this README and the numbers the web page leads with, from the build output and writes `docs/facts.json`. See "The numbers" below.
- `sql/headline.sql` recounts the headline in SQL. Open it in DataGrip on a DuckDB data source.
- `make pushcheck` draws 20 real rounds so the push rule can be marked right or wrong by eye.
- `.venv/bin/python checks/core.py` recounts every fair comparison with a second copy of the maths and replays three series from the data.
- `cd web && npm install && npm run dev` opens the one screen. Hold the big ability key (or press its letter) to swap the rounds with no defender ability for the rounds where a defender cast it. Then pick the opponent and one of its most common pushes (a site plus a time group).
- The map draws that team's rounds thick, over the faint fair rounds from all teams on the same push. This needs the match data on the same machine. Without it the page says the round paths are not connected.
- The table names each response in full, for example "Omen smoke (Dark Cover)", with the fair test gaps, the range and a verdict. Rows with no clear effect are greyed out. Responses with too few rounds are behind a tick box, with their round counts and no gap.
- One line says how the team differs from other teams in plants and round wins, on attacker full buys. Under 20 team rounds on the push it widens to the whole site, and under 20 there it says too few rounds to tell. On 2026-12-25, 866 of 1,082 team and push views said too few, and 17 of the other 216 showed a clear gap.
- Another line says where the push went when it did not plant: how many of those rounds reached another site, which site, and how many planted there, next to the same count for every team. Under 20 such rounds it says too few rounds to tell.
- "Open the one-page plan" shows the calls for that push with the round counts behind each, the other time groups on the same site, and the limits. It prints on one A4 page.

## The rules, in plain words

- A push arrives when 3 living attackers stand within 22 m of a site centre. Site centres come from valorant-api.com.
- A response is a defender ability cast within 40 m of that site in the 10 seconds before.
- Outcomes: planted on that site, turned back (the group showed up at another site or planted there), defence held (no plant and the defenders won the round), or wiped (no plant, but the attackers won the round anyway by killing the defence). Wiped is not a stop. In the last run 378 of 1,772 no-plant rounds were wiped.
- A push is a site plus a time group: early (first 20 seconds), middle (20 to 40) or late (after 40).

## The fair test

- Only fair rounds count: both teams on a full buy (team loadout of 19,500 or more) and at least one living defender within 40 m of the site when the push arrives.
- A response is compared with no response only among rounds with the same number of living players on each side, for example 5 against 4. The layers are combined with Cochran-Mantel-Haenszel weights.
- Gaps are in points, response minus no response, with a 95% range. Below zero means the attackers did worse.
- Verdicts: held up (the whole round win range is below zero), only cut plants (fewer plants for sure, round win unclear), went worse, no clear effect, or too few rounds (under 20 matched rounds on either side).
- The newest rounds (on or after 2026-03-27, 2,016 of them) are held out. The table on the page uses all rounds. `sh scripts/facts.sh` picks on the older rounds and reads the newest ones once.

## The numbers

Run `sh scripts/facts.sh` after `make build`. Last run 2026-12-31, Haven only.

- 396 games, 8,137 rounds, 6,788 with a push, 3,243 fair rounds.
- The page leads with numbers from all rounds, not from the split into older and newest. `sh scripts/facts.sh` recounts them from the rounds and stops if the page's files differ: 411 answers tried, 32 with 20 matched rounds on each side, 4 that held up.
- The four rows under the page's headline give the plain share of rounds the attackers won without the ability and with it. Omen smoke (Dark Cover) on late C: 60% (119 of 199) against 44% (34 of 78). Omen blind (Paranoia) on late C: 60% (122 of 202) against 44% (21 of 48). Omen smoke on middle B: 55% (57 of 104) against 33% (13 of 39). Breach stun (Fault Line) on late A: 55% (164 of 299) against 36% (13 of 36). The verdict uses the matched gap, which the script prints next to each row.
- Older rounds: 4,772 pushes, 2,233 of them fair. Held out, newest: 2,016 pushes, 1,010 of them fair.
- The headline was picked on the older rounds only: the response with the largest drop in attacker round wins whose range stays below zero. That was Omen blind (Paranoia) on late C pushes: 23 points fewer attacker round wins (range 39 to 7 fewer), 31 rounds against 145.
- Read once on the newest rounds, it did not hold up: 4 points fewer (range 18 fewer to 9 more), 15 rounds against 53. That is under the floor of 20 rounds, so the honest answer is "not confirmed", not "wrong".
- The simple table (plant rate, same attacker buy, nothing else matched) calls 16 plant gaps real on the older rounds. 11 of those pass the fair test on the older rounds. 2 get the same verdict on the newest rounds.
- On the newest rounds alone, those 16 simple calls split like this: 2 do not pass the fair test, 3 pass it, and 11 have too few rounds to tell. Of the 2 that did not pass, Omen smoke (Dark Cover) on early C pushes went worse, and Omen smoke on late C pushes showed no clear effect on 20 rounds against 49. No clear effect means unproven, not shown wrong. The newest rounds cannot judge most of the rest.
- Counted the strict way, 14 of 16 did not hold both times: 5 fail the fair test on the older rounds, 8 have too few new rounds to tell, and 1 gets a different verdict on the new rounds. Most of that 14 is small sample, not proof that the simple call is wrong.
- The 2 that held both times are Omen smoke (Dark Cover) on late A pushes and on middle C pushes. Both are "only cut plants": fewer plants, no clear change in who won the round. No response is confirmed to cut attacker round wins on the newest rounds. Each call is listed under `calls` in `docs/facts.json`.
- Push rule checked by eye: 15 of 20 rounds were right to both readers. That is under the pass mark of 16 we set before looking, so the rule did not pass. The readers were two AI models from different companies, not a person: claude-opus-5-6 from Anthropic and gpt-6-sol from OpenAI, each alone, one call each ([the plan and the exact question](docs/PUSH_READ.md), [every answer](docs/push_read.csv)). Neither called the site wrong. One "wrong" was a spread-out group, and the other four were "unsure" from one or both readers, mostly because the drawing does not show whether the group went on into the site. So read "a push arrives" as "a push reaches the approach".
- This is the second reading of the same 20 rounds. The first gave 12 of 20, but its drawings were faulty: the letter for site A was off the picture, the letter B sat on the edge of the A circle, and a cross showed where the spike went down later. `wst/pushcheck.py` now puts each letter inside its own circle and draws nothing from after the arrival. A second reading of rounds already seen once is weaker than a first reading of new rounds.
- The held-out test is small: one map, 1,010 fair rounds. Most calls that fail there fail for too few rounds.
- `sql/headline.sql` picks the same headline and returns the same counts, 15 and 53, from a different engine (DuckDB). `checks/claims.py` compares the two.

## What it does not do

- It does not know where an ability landed. The data gives where the caster stood.
- The counts show what happened next. They do not prove the ability caused it. The fair test removes the buy and the player count as reasons, not every reason.
- The last run made 32 comparisons with enough rounds. At a 95% range, one or two can pass by luck, and the held-out test below says the same: the strongest one did not hold up on the newest rounds.
- A defender counts as near the site from the last position the data has for them, which can be a few seconds old.
- Positions arrive only when something happens in the round, about every 2 seconds per player, so arrival times are grouped in 10 second steps.
- Round paths draw only on a machine that holds the match data. The data is licensed and is not in this repo.
- The team line uses a 99% range because it is made for every team and push. It is not matched for player counts. With 216 comparisons, about 4 can still pass by luck.
- The calls in the plan come from every team's rounds, not only the opponent's. No team has enough rounds on one push and one response to judge alone.
- 172 path points in the data sit outside the map image (136 rounds). The page leaves those points out and says how many under the table for the team and push on screen. The cause in the position data is not found yet.
- With a team picked, the map key names that team's rounds and the faint rounds from all teams. The team's rounds that the defence held (no plant, attackers lost the round) are yellow at all times, and the line under the table says how many. This only happens on a machine that holds the match data. Anywhere else no team's rounds are drawn and the page says "not connected".
- One map so far. The plan is printed, not saved. A public copy of the page shows pooled counts only, and its lines are drawn from those counts.

## With the match data

Do the steps in "Try it without the match data" first. Then clone `cloud9esports/stl-hackathon-2026-grid-starter` next to this folder, or set `STL_DATA_DIR` to where it is. Read its licence first. Then:

```
make spike && make build
```
