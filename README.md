# What Stopped Them

For VALORANT and Game Changers coaches: pick the opponent's favourite push and see what real teams did just before it, and what happened next.

![The page with Team Liquid Visa picked: its newest rounds drawn thick over Haven, and the four answers that held up](docs/media/page.png)

Live page: https://anudeepb.tech/hackathon/cloud9. It shows the pooled counts for every push, and each team's newest 8 rounds on its most common push. The rest of a team's rounds draw only on a machine that holds the match data.

Built for the Cloud9 x JetBrains Sky's The Limit Hackathon 2026, on the official GRID match data. It is a student project, not made or endorsed by Cloud9, JetBrains, GRID or Riot Games.

Licence: MIT, see [LICENSE](LICENSE). The licence covers the code. The GRID match data has its own terms and is not in this repo.

## Where each tool does its job

| Tool | Its job here | Where |
|---|---|---|
| PyCharm | The update of January 2, 2027: the edits went in through its MCP server, its inspections checked every changed file and caught one function that was in a file three times, and its test runner showed the old edge test failing | [docs/JETBRAINS_LOG.md](docs/JETBRAINS_LOG.md), [AI_SHOWCASE.md](AI_SHOWCASE.md), [.idea](.idea) |
| GRID match data | Player positions, ability casts, plants and round winners for 396 pro games | [wst/feed.py](wst/feed.py) |
| Python | Finds the second a group arrives, what the defence cast just before, and how the round ended | `find_push`, `responses` and `outcome` in [wst/pushes.py](wst/pushes.py) |
| The fair test | Compares only rounds with full buys and the same players alive, with Cochran-Mantel-Haenszel weights | `compare` in [wst/fair.py](wst/fair.py) |
| DuckDB | Counts the headline a second time, in SQL | [sql/headline.sql](sql/headline.sql) |
| React and canvas | The map, the hold, the table and the one-page plan | [web/src/App.jsx](web/src/App.jsx), [web/src/scene.js](web/src/scene.js) |
| valorant-api.com | The minimap picture, the site centres and the ability names | [wst/maps.py](wst/maps.py) |

## Try it without the match data

You need Python 3, Node and make. Tested on Python 3.13 and Node 24 on macOS. This block sets up, runs the tests and builds the page:

```
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
make test
npm --prefix web ci
npm --prefix web run build
```

The built page is in `web/dist`. Run `npm --prefix web run preview` to open it. It shows the pooled counts from the last build and the small team excerpt, which are in the repo as `web/public/pooled.json` and `web/public/teams.json`. The other round paths are not connected without the data, and the page says so.

`make build`, `make spike`, `make pushcheck` and `sh scripts/facts.sh` need the match data. Without it `make build` stops with one line that says the data is missing. See "With the match data" at the end.

## What runs today

- `make spike` reads one real series and checks the data: positions, ability casts, round winners and the minimap transform. Each passing run is logged in [docs/PROOF.md](docs/PROOF.md).
- `make build` finds pushes on Haven in every valid game and writes pooled counts to `web/public/pooled.json`. The last run read 396 games and 8,137 rounds and found a push in 6,604 of them (2027-01-02). It takes about a minute. If any match file cannot be read it stops with one line and leaves the old counts alone.
- The same command prints the fair test: each defender response against no response, with the gap in attacker round wins and in plants, a 95% range and a verdict. The last run used 3,156 fair rounds and gave 4 responses that held up, 21 that only cut plants, 2 that went worse and 8 with no clear effect. 371 more had too few rounds to tell.
- `make test` runs 42 tests on the push rules, the fair test, the facts script and the SQL recount.
- `sh scripts/facts.sh` prints every number in this README and the numbers the web page leads with, from the build output and writes `docs/facts.json`. See "The numbers" below.
- `sql/headline.sql` recounts the headline in SQL. Open it in DataGrip on a DuckDB data source.
- `make pushcheck` draws 20 real rounds so the push rule can be marked right or wrong by eye.
- `.venv/bin/python checks/core.py` recounts every fair comparison with a second copy of the maths and replays three series from the data.
- `npm --prefix web run dev` opens the one screen, after `npm --prefix web ci` from the block above. Hold the big ability key (or press its letter) to swap the rounds with no defender ability for the rounds where a defender cast it. Then pick the opponent and one of its most common pushes (a site plus a time group).
- The map draws that team's rounds thick, over faint lines for the fair rounds of all teams on the same push: the ones with no defender ability, or the ones with the ability you hold. On the public link that is the team's newest 8 rounds on its most common push, for 140 teams, and the faint lines are drawn from counts. Each of those rounds is only the centre of the attackers every 5 seconds, the ending, the winner and the abilities cast. No match, date or player is in it.
- The table names each response in full, for example "Omen smoke (Dark Cover)", with the fair test gaps, the range and a verdict. Rows with no clear effect are greyed out. Responses with too few rounds are behind a tick box, with their round counts and no gap.
- One line says how the team differs from other teams in plants and round wins, on attacker full buys. Under 20 team rounds on the push it widens to the whole site, and under 20 there it says too few rounds to tell. On 2027-01-02, 858 of 1,074 team and push views said too few, and 14 of the other 216 showed a clear gap.
- Another line says where the push went when it did not plant: how many of those rounds reached another site, which site, and how many planted there, next to the same count for every team. Under 20 such rounds it says too few rounds to tell.
- "Open the one-page plan" shows the calls for that push with the round counts behind each, the other time groups on the same site, and the limits. It prints on one A4 page.

## The rules, in plain words

- A push arrives when 3 living attackers stand within 22 m of a site centre and at least one of them is within 13 m, where 99% of the plants on Haven go down. Site centres come from valorant-api.com.
- A response is a defender ability cast within 40 m of that site in the 10 seconds before.
- Outcomes: planted on that site, turned back (the group showed up at another site or planted there), defence held (no plant and the defenders won the round), or wiped (no plant, but the attackers won the round anyway by killing the defence). Wiped is not a stop. In the last run 375 of 1,687 no-plant rounds were wiped.
- A push is a site plus a time group: early (first 20 seconds), middle (20 to 40) or late (after 40).

## The fair test

- Only fair rounds count: both teams on a full buy (team loadout of 19,500 or more) and at least one living defender within 40 m of the site when the push arrives.
- A response is compared with no response only among rounds with the same number of living players on each side, for example 5 against 4. The layers are combined with Cochran-Mantel-Haenszel weights.
- Gaps are in points, response minus no response, with a 95% range. Below zero means the attackers did worse.
- Verdicts: held up (the whole round win range is below zero), only cut plants (fewer plants for sure, round win unclear), went worse, no clear effect, or too few rounds (under 20 matched rounds on either side).
- The newest rounds (on or after 2026-03-27, 1,964 of them) are held out. The table on the page uses all rounds. `sh scripts/facts.sh` picks on the older rounds and reads the newest ones once.

## The numbers

Run `sh scripts/facts.sh` after `make build`. Last run 2027-01-02, Haven only.

- 396 games, 8,137 rounds, 6,604 with a push, 3,156 fair rounds.
- The page leads with numbers from all rounds, not from the split into older and newest. `sh scripts/facts.sh` recounts them from the rounds and stops if the page's files differ: 406 answers tried, 35 with 20 matched rounds on each side, 4 that held up.
- The four rows under the page's headline give the plain share of rounds the attackers won without the ability and with it. The verdict uses the matched gap, which the script prints next to each row.

| Answer | Attack | Without it | With it |
|---|---|---|---|
| Omen smoke (Dark Cover) | late A | 57% (167 of 294) | 43% (43 of 99) |
| Omen blind (Paranoia) | late C | 62% (124 of 200) | 45% (28 of 62) |
| Omen blind (Paranoia) | middle A | 59% (91 of 155) | 38% (10 of 26) |
| Breach wall charge (Aftershock) | late A | 56% (138 of 246) | 25% (5 of 20) |

- On the newest rounds alone, Omen smoke on late A holds up too: 21 points fewer attacker round wins (range 38.1 to 4.5 fewer), 34 rounds against 87. On the older rounds alone it cut plants, and the round win gap was not clear (8 points fewer, range 20 fewer to 4 more). The other three have under 20 newest rounds, too few to judge.
- Older rounds: 4,640 pushes, 2,172 of them fair. Held out, newest: 1,964 pushes, 984 of them fair.
- The strongest answer on the older rounds alone was Omen blind on middle A pushes: 21 points fewer attacker round wins (range 39 to 3 fewer), 20 rounds against 107. The newest rounds have it only 5 times, so it is not confirmed and not shown wrong.
- The simple table (plant rate, same attacker buy, nothing else matched) calls 23 plant gaps real on the older rounds. 13 of those pass the fair test on the older rounds. 2 get the same verdict on the newest rounds: Omen smoke on late C and on middle C, both "only cut plants".
- On the newest rounds alone, those 23 simple calls split like this: none fails the fair test, 5 pass it, and 18 have too few rounds to tell. Most of that is small sample, not proof either way.
- The held-out test is small: one map, 984 fair rounds.
- `sql/headline.sql` picks the same strongest answer and returns the same counts from a different engine (DuckDB). `checks/claims.py` compares the two.

### Is the push rule right?

Not often enough yet. Everything above rests on it, so it is checked by eye, with the plan and a pass mark of 16 of 20 written down before anything is drawn ([the plan and every result](docs/PUSH_READ.md)). The readers are two AI models from different companies, not a person: claude-opus-5-6 from Anthropic and gpt-6-sol from OpenAI, each alone.

- The rule in use: 14 of 20 rounds were right to both readers ([every answer](docs/push_read_2027.csv)). These were 20 new rounds, read once. Under the pass mark, so it did not pass.
- The rule before it, three attackers within 22 m and nothing more, got 12 of 20, then 15 of 20 on the same rounds with repaired drawings. It often fired at the edge of the circle, so the 13 m was added.
- That one change replaced three of the four answers that held up. Only Omen blind on late C was in both lists. So read each answer as "this is what the counts say under this rule".
- In 2 of the 6 misses the rule had counted a third attacker who died at that very second. That happens in about 2% of pushes. In the other 4 the group was split or still near the entrance. Both are the next fix.

## What it does not do

- It does not know where an ability landed. The data gives where the caster stood.
- The counts show what happened next. They do not prove the ability caused it. The fair test removes the buy and the player count as reasons, not every reason.
- The last run made 35 comparisons with enough rounds. At a 95% range, about one can pass by luck.
- A defender counts as near the site from the last position the data has for them, which can be a few seconds old.
- Positions arrive only when something happens in the round, about every 2 seconds per player, so arrival times are grouped in 10 second steps.
- The match data is licensed and is not in this repo. The public page draws only the small team excerpt. Every other round path needs a machine that holds the data.
- The team line uses a 99% range because it is made for every team and push. It is not matched for player counts. With 216 comparisons, about 4 can still pass by luck.
- The calls in the plan come from every team's rounds, not only the opponent's. No team has enough rounds on one push and one response to judge alone.
- 170 path points in the data sit outside the map image (134 rounds). The page leaves those points out and says how many under the table for the team and push on screen. The cause in the position data is not found yet.
- With a team picked, the map key names that team's rounds and the faint rounds from all teams. The team's rounds that the defence held (no plant, attackers lost the round) are yellow at all times, and the line under the table says how many. On the public link this works for the team's most common push. For its other pushes the page says "not connected".
- One map so far. The plan is printed, not saved. On a public copy the faint lines are drawn from the pooled counts.

## With the match data

Do the steps in "Try it without the match data" first. Then clone `cloud9esports/stl-hackathon-2026-grid-starter` next to this folder, or set `STL_DATA_DIR` to where it is. Read its licence first. Then:

```
make spike && make build
```
