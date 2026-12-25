import React, { useEffect, useMemo, useRef, useState } from "react";
import { abilityName } from "./abilities.js";
import { MIN_ROUNDS, evenSample, fairRows, gapText, groupOf, groupWords, pct, signed, teamLine, teamPushes, toCells } from "./stats.js";

const COLOURS = { planted: "#3ddc97", wiped: "#8fd0ff", turned_back: "#ff4655", held: "#f5b942" };
const WORDS = { planted: "planted here", wiped: "no plant, attackers won anyway", turned_back: "turned back", held: "defence held" };
const MAX_SAMPLE = 60;
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const onImage = ([u, v]) => u >= 0 && u <= 1 && v >= 0 && v <= 1;

const VERDICT_WORDS = {
  "held up": ["Held up", "attackers won the round less often"],
  "only cut plants": ["Only cut plants", "fewer plants, round win not clearly changed"],
  "went worse": ["Went worse", "attackers did better against it"],
  "no clear effect": ["No clear effect", "the gap could be chance"],
  "too few rounds": ["Too few rounds", `under ${MIN_ROUNDS} matched rounds on one side`],
};

// The team's own rounds on this push, bright, over a faint sample of every other team's rounds on the same push.
function MapCanvas({ pooled, paths, push, team, teamName, response }) {
  const ref = useRef(null);
  const [img, setImg] = useState(null);
  useEffect(() => {
    const i = new Image();
    i.onload = () => setImg(i);
    i.src = pooled.minimap;
  }, [pooled.minimap]);

  const drawn = useMemo(() => {
    if (!paths || !push) return null;
    const here = paths.filter(
      (p) => p.site === push.site && groupOf(p.bucket, pooled.rules.groups) === push.group && (!response || p.responses.includes(response))
    );
    const mine = here.filter((p) => p.team === team);
    const rest = here; // every team, this one included, so the label 'all teams' is true
    // A few position samples in the data sit far outside the map. They are left out of the line, and counted.
    let skipped = 0;
    const clean = (p) => {
      const path = p.path.filter(onImage);
      skipped += p.path.length - path.length;
      return { ...p, path };
    };
    const bright = mine.map(clean);
    const faint = evenSample(rest, MAX_SAMPLE).map(clean);
    const offmap = [...bright, ...faint].reduce((n, p) => n + p.path.filter((pt) => !onImage(pt)).length, 0);
    return { bright, faint, restTotal: rest.length, skipped, offmap };
  }, [paths, push, team, response, pooled.rules.groups]);

  useEffect(() => {
    const c = ref.current;
    if (!c) return;
    const g = c.getContext("2d");
    const s = c.width;
    g.clearRect(0, 0, s, s);
    if (img) g.drawImage(img, 0, 0, s, s);
    const line = (p) => {
      g.beginPath();
      p.path.forEach(([u, v], i) => (i ? g.lineTo(u * s, v * s) : g.moveTo(u * s, v * s)));
      g.stroke();
    };
    if (drawn) {
      g.lineWidth = 1.5;
      g.strokeStyle = "rgba(255,255,255,0.16)";
      drawn.faint.forEach(line);
      g.lineWidth = 3;
      for (const p of drawn.bright) {
        if (!p.path.length) continue;
        g.strokeStyle = g.fillStyle = COLOURS[p.outcome];
        line(p);
        const [u, v] = p.path[p.path.length - 1];
        g.beginPath();
        g.arc(u * s, v * s, 5, 0, 7);
        g.fill();
      }
    }
    g.font = "bold 22px system-ui";
    g.fillStyle = "#fff";
    for (const [name, [u, v]] of Object.entries(pooled.sites)) g.fillText(name, u * s - 7, v * s + 8);
  }, [img, drawn, pooled.sites]);

  const hooks = drawn ? { "data-team-rounds": drawn.bright.length, "data-offmap": drawn.offmap } : {};
  return (
    <div className="map">
      <canvas ref={ref} width={720} height={720} {...hooks} />
      {paths === null && (
        <p className="notice">
          Round paths are not connected on this link. The match data is licensed, so single rounds only draw on the
          machine that holds it. The counts are real.
        </p>
      )}
      {drawn && (
        <p className="legend">
          <b>Bright: {drawn.bright.length} {teamName} rounds</b> on this push{response ? ` with ${abilityName(response)} cast` : ""}, coloured by how they ended:
          {Object.keys(COLOURS).map((k) => (
            <span key={k} style={{ color: COLOURS[k] }}> ■ {WORDS[k]}</span>
          ))}
          . <b>Faint: a sample of {drawn.faint.length} of {drawn.restTotal} rounds from all teams</b> on the same push. Each line
          is the centre of the living attackers, one point per 5 seconds, until 30 seconds after they reach the site.
          {drawn.skipped > 0 && ` ${drawn.skipped} points in the data sat outside the map image and are left out.`}
        </p>
      )}
    </div>
  );
}

function lineText(l, name, site) {
  if (l.few)
    return `Too few rounds to tell how ${name} differs: ${l.n} full-buy rounds on this push and ${l.siteN} on ${site} site at any time. The floor is ${MIN_ROUNDS}.`;
  const where = l.scope === "push" ? "on this push" : `on ${site} site at any time (too few on this push alone)`;
  const t = l.team;
  const o = l.others;
  const facts = `${name} planted in ${t.planted} of ${t.n} full-buy rounds ${where} (${pct(t.planted, t.n)}%) and won ${t.attackers_won} (${pct(t.attackers_won, t.n)}%). Other teams planted in ${pct(o.planted, o.n)}% and won ${pct(o.attackers_won, o.n)}% of ${o.n.toLocaleString()} rounds.`;
  const clear = (g) => g.lo > 0 || g.hi < 0;
  const say = (g, what) => `${what} ${Math.abs(Math.round(g.gap))} points ${g.gap > 0 ? "more" : "less"} often (99% range ${signed(g.lo)} to ${signed(g.hi)})`;
  const parts = [clear(l.plant) && say(l.plant, "plants"), clear(l.win) && say(l.win, "wins the round")].filter(Boolean);
  return parts.length
    ? `${name} ${parts.join(" and ")} than other teams. ${facts} Not matched for player counts.`
    : `${name} does not clearly differ from other teams here. ${facts} Not matched for player counts.`;
}

function Plan({ pooled, t, push, rows, line }) {
  const groups = pooled.rules.groups;
  const call = { "held up": "Use", "only cut plants": "Buys time only", "went worse": "Avoid" };
  const calls = rows.filter((f) => call[f.verdict]);
  const noise = rows.filter((f) => f.verdict === "no clear effect");
  const few = rows.filter((f) => f.verdict === "too few rounds").length;
  const others = groups.map(([g]) => g).filter((g) => g !== push.group);
  const tested = pooled.fair.filter((f) => f.verdict !== "too few rounds").length;
  return (
    <section className="plan" data-plan>
      <h2>Plan against {t.name}: {push.site} site, {groupWords(push.group, groups)}</h2>
      <p>
        Map: {cap(pooled.map)}. Counts built {pooled.built}. Newest {t.name} round: {t.newest}. {t.name} made this push in{" "}
        {push.n} rounds ({push.full} on a full buy), planted in {push.planted} and won {push.attackers_won}.
      </p>
      <p><b>How they differ.</b> {line}</p>
      <h3>What to cast in the {pooled.rules.response_window_s} seconds before they arrive</h3>
      {calls.length === 0 && <p>No response passed the fair test on this push. Nothing here is a call.</p>}
      <ul>
        {calls.map((f) => (
          <li key={f.response}>
            <b>{call[f.verdict]}: {abilityName(f.response)}.</b> {VERDICT_WORDS[f.verdict][0]}. Attacker round wins {gapText(f.win_gap, f.win_range)} points,
            plants {gapText(f.plant_gap, f.plant_range)} points. From {f.n_resp} rounds with it against {f.n_none} rounds without.
          </li>
        ))}
        {noise.length > 0 && (
          <li>
            <b>No clear effect:</b> {noise.map((f) => `${abilityName(f.response)}, ${f.n_resp} rounds`).join("; ")}.
          </li>
        )}
        {few > 0 && <li>{few} more responses had too few rounds to judge.</li>}
      </ul>
      <h3>Other times on {push.site} site, every team</h3>
      <ul>
        {others.map((g) => {
          const r = fairRows(pooled.fair, push.site, g).filter((f) => call[f.verdict]);
          return (
            <li key={g}>
              <b>{groupWords(g, groups)}:</b>{" "}
              {r.length ? r.map((f) => `${abilityName(f.response)} ${VERDICT_WORDS[f.verdict][0].toLowerCase()} (${f.n_resp} rounds)`).join("; ") : "nothing passed the fair test"}.
            </li>
          );
        })}
      </ul>
      <h3>Limits</h3>
      <p>
        The calls come from every team's rounds, not only {t.name}'s. The data gives where the caster stood, so this plan
        does not know where an ability landed. It cannot prove the ability caused the result. It compares only rounds
        where both teams had a full buy, a living defender was within {pooled.rules.near_radius_cm / 100} m, and the same
        number of players were alive on each side. Gaps are in points with the range the true gap sits in 19 times out of
        20. Across the map {tested} responses had enough rounds, so one or two can pass by luck.
      </p>
      <button className="print" onClick={() => window.print()}>Print this page</button>
    </section>
  );
}

export default function App() {
  const [pooled, setPooled] = useState(null);
  const [error, setError] = useState(null);
  const [paths, setPaths] = useState(undefined); // undefined loading, null not connected
  // ?team=ID&push=C|late&response=dark-cover opens the screen on one view, so a link can be shared
  const q = new URLSearchParams(window.location.search);
  const [team, setTeam] = useState(q.get("team") || "");
  const [pushKey, setPushKey] = useState(q.get("push") || "");
  const [response, setResponse] = useState(q.get("response") || "");
  const [showFew, setShowFew] = useState(false);
  const [planOpen, setPlanOpen] = useState(false);

  useEffect(() => {
    fetch("/pooled.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("no pooled.json"))))
      .then(setPooled)
      .catch(() => setError("No counts found. Run `make build` first."));
    fetch("/local/paths.json")
      .then((r) => (r.ok && (r.headers.get("content-type") || "").includes("json") ? r.json() : null))
      .then(setPaths)
      .catch(() => setPaths(null));
  }, []);

  const cells = useMemo(() => (pooled ? toCells(pooled) : []), [pooled]);
  const teams = useMemo(
    () => (pooled ? Object.entries(pooled.teams).map(([id, t]) => ({ id, ...t })).sort((a, b) => b.pushes - a.pushes) : []),
    [pooled]
  );
  const pushes = useMemo(() => (pooled && team ? teamPushes(cells, team, pooled.rules.groups) : []), [cells, team, pooled]);
  const push = pushes.find((p) => p.key === pushKey);
  const rows = useMemo(() => (pooled && push ? fairRows(pooled.fair, push.site, push.group) : []), [pooled, push]);
  const line = useMemo(() => (pooled && push ? teamLine(cells, team, push, pooled.rules.groups) : null), [cells, team, push, pooled]);

  if (error) return <main><h1>What Stopped Them</h1><p className="notice">{error}</p></main>;
  if (!pooled) return <main><h1>What Stopped Them</h1><p>Loading counts.</p></main>;

  const groups = pooled.rules.groups;
  const mapName = cap(pooled.map);
  const t = teams.find((x) => x.id === team);
  const pick = (id, key) => { setTeam(id); setPushKey(key); setResponse(""); setPlanOpen(false); };
  const example = () => {
    const first = teams[0];
    pick(first.id, teamPushes(cells, first.id, groups)[0].key);
  };
  const judged = rows.filter((f) => f.verdict !== "too few rounds");
  const few = rows.length - judged.length;
  const shown = showFew ? rows : judged;
  const all = pooled.fair.filter((f) => f.verdict !== "too few rounds");
  const count = (v) => all.filter((f) => f.verdict === v).length;
  const lineWords = line && t ? lineText(line, t.name, push.site) : "";

  return (
    <main className={planOpen ? "has-plan" : ""}>
      <header>
        <h1>What Stopped Them</h1>
        <p>Pick an opponent and their favourite push. See which defender abilities really changed the round.</p>
      </header>
      <section className="grid">
        <div className="pick">
          <h2>1. Opponent</h2>
          <select value={team} onChange={(e) => pick(e.target.value, "")}>
            <option value="">Choose a team</option>
            {teams.map((x) => (
              <option key={x.id} value={x.id}>{x.name} ({x.pushes} pushes)</option>
            ))}
          </select>
          {!team && <button className="main" data-main onClick={example}>Show me an example</button>}
          {!team && (
            <p className="small">
              Map: {mapName}. {pooled.rounds.toLocaleString()} real rounds from {pooled.games} games. Built {pooled.built}.
            </p>
          )}
          {t && <p className="small">Newest round on this map: {t.newest}</p>}
          {t && <h2>2. Their most common pushes</h2>}
          {pushes.map((p) => (
            <button key={p.key} data-push={p.key} className={p.key === pushKey ? "on" : ""} onClick={() => pick(team, p.key)}>
              {p.site} site, {groupWords(p.group, groups)}<b>{p.n} rounds</b>
            </button>
          ))}
          {t && <p className="small">A push is 3 living attackers reaching a site. The time is counted from the start of the round.</p>}
        </div>

        <MapCanvas pooled={pooled} paths={paths} push={push} team={team} teamName={t ? t.name : ""} response={response} />

        <div className="table">
          {!push && <p className="small">{t ? "Choose one of their pushes." : "Choose a team, or open the example."}</p>}
          {push && t && (
            <>
              <h2>3. Did it stop them? {push.site} site, {groupWords(push.group, groups)}</h2>
              <p className="line" data-team-line data-n={line.n}>{lineWords}</p>
              {judged.length === 0 && <p className="small">No response has {MIN_ROUNDS} matched rounds on both sides of this push. Too few rounds to tell.</p>}
              {shown.length > 0 && (
                <table>
                  <thead>
                    <tr><th>Defender response</th><th>Rounds, with and without</th><th>Attacker round win</th><th>Plant rate</th><th>Verdict</th></tr>
                  </thead>
                  <tbody>
                    {shown.map((f) => (
                      <tr
                        key={f.response}
                        data-response={f.response}
                        className={`${f.verdict === "no clear effect" ? "noise" : ""} ${f.verdict === "too few rounds" ? "few" : ""} ${f.response === response ? "on" : ""}`}
                        onClick={() => setResponse(f.response === response ? "" : f.response)}
                      >
                        <td>{abilityName(f.response)}</td>
                        <td>{f.n_resp} with, {f.n_none} without</td>
                        <td>{gapText(f.win_gap, f.win_range)}</td>
                        <td>{gapText(f.plant_gap, f.plant_range)}</td>
                        <td><b>{VERDICT_WORDS[f.verdict][0]}</b><br /><span className="small">{VERDICT_WORDS[f.verdict][1]}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {few > 0 && (
                <label className="small">
                  <input type="checkbox" checked={showFew} onChange={(e) => setShowFew(e.target.checked)} /> Also list the {few} responses
                  with too few rounds to judge
                </label>
              )}
              <p className="small">
                Every team's rounds, in points, response minus no response. Below zero means the attackers did worse. The
                bracket is the range the true gap sits in 19 times out of 20. Only rounds where both teams had a full buy,
                a living defender was within {pooled.rules.near_radius_cm / 100} m of the site, and the same number of
                players were alive on each side. A response is a defender ability cast near the site in the{" "}
                {pooled.rules.response_window_s} seconds before the push arrives. The data gives where the caster stood,
                not where the ability landed. {paths ? "Click a row to draw only the rounds with that response." : ""}
              </p>
              <p className="small">
                Across {mapName}, {all.length} responses had enough rounds: {count("held up")} held up, {count("only cut plants")} only
                cut plants, {count("went worse")} went worse and {count("no clear effect")} showed no clear effect. With this
                many comparisons, one or two can pass by luck.
              </p>
              <button className="main" onClick={() => setPlanOpen(!planOpen)}>{planOpen ? "Hide the one-page plan" : "Open the one-page plan"}</button>
            </>
          )}
        </div>
      </section>
      {planOpen && push && t && <Plan pooled={pooled} t={t} push={push} rows={rows} line={lineWords} />}
    </main>
  );
}
