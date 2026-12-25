// Count the team lines the page can show, with the page's own code (web/src/stats.js).
// Prints one JSON object. Used by scripts/facts.sh.
import { readFileSync } from "node:fs";
import { teamLine, teamPushes, toCells } from "../web/src/stats.js";

const pooled = JSON.parse(readFileSync(new URL("../web/public/pooled.json", import.meta.url)));
const cells = toCells(pooled);
const groups = pooled.rules.groups;
let views = 0, few = 0, clear = 0;
for (const team of Object.keys(pooled.teams)) {
  for (const push of teamPushes(cells, team, groups)) {
    views++;
    const line = teamLine(cells, team, push, groups);
    if (line.few) few++;
    else if (line.plant.hi < 0 || line.plant.lo > 0 || line.win.hi < 0 || line.win.lo > 0) clear++;
  }
}
console.log(JSON.stringify({ teams: Object.keys(pooled.teams).length, team_views: views, team_views_too_few: few, team_views_compared: views - few, team_views_clear_gap: clear }));
