import React, { useEffect, useMemo, useRef, useState } from "react";
import { MIN_ROUNDS, favouritePushes, gapText, groupOf, pct, pushLabel, responsesFor, toCells } from "./stats.js";

const COLOURS = { planted: "#3ddc97", wiped: "#8fd0ff", turned_back: "#ff4655", held: "#f5b942" };
const WORDS = { planted: "planted here", wiped: "no plant, attackers won anyway", turned_back: "turned back", held: "defence held" };
const MAX_PATHS = 40;

function MapCanvas({ pooled, paths, push, response }) {
  const ref = useRef(null);
  const [img, setImg] = useState(null);
  useEffect(() => {
    const i = new Image();
    i.onload = () => setImg(i);
    i.src = pooled.minimap;
  }, [pooled.minimap]);

  const shown = useMemo(() => {
    if (!paths || !push) return [];
    return paths
      .filter((p) => p.site === push.site && p.bucket === push.bucket && p.buy === push.buy)
      .filter((p) => !response || p.responses.includes(response))
      .slice(0, MAX_PATHS);
  }, [paths, push, response]);

  useEffect(() => {
    const c = ref.current;
    if (!c) return;
    const g = c.getContext("2d");
    const s = c.width;
    g.clearRect(0, 0, s, s);
    if (img) g.drawImage(img, 0, 0, s, s);
    g.font = "bold 22px system-ui";
    g.fillStyle = "#fff";
    for (const [name, [u, v]] of Object.entries(pooled.sites)) g.fillText(name, u * s - 7, v * s + 8);
    g.lineWidth = 2.5;
    g.globalAlpha = 0.75;
    for (const p of shown) {
      g.strokeStyle = COLOURS[p.outcome];
      g.beginPath();
      p.path.forEach(([u, v], i) => (i ? g.lineTo(u * s, v * s) : g.moveTo(u * s, v * s)));
      g.stroke();
      const [u, v] = p.path[p.path.length - 1];
      g.fillStyle = COLOURS[p.outcome];
      g.beginPath();
      g.arc(u * s, v * s, 4, 0, 7);
      g.fill();
    }
    g.globalAlpha = 1;
  }, [img, shown, pooled.sites]);

  return (
    <div className="map">
      <canvas ref={ref} width={720} height={720} />
      {paths === null && (
        <p className="notice">
          Round paths are not connected on this link. The match data is licensed, so single rounds only draw on the
          machine that holds it. The counts on the right are real.
        </p>
      )}
      {paths && push && (
        <p className="legend">
          {shown.length} real rounds drawn (at most {MAX_PATHS}). Each line is the centre of the living attackers, one
          point per 5 seconds, until 30 seconds after they reach the site.{" "}
          {Object.keys(COLOURS).map((k) => (
            <span key={k} style={{ color: COLOURS[k] }}> ■ {WORDS[k]}</span>
          ))}
        </p>
      )}
    </div>
  );
}

function Bar({ c }) {
  return (
    <div className="bar" title={`${c.planted} planted, ${c.wiped} no plant but attackers won, ${c.turned_back} turned back, ${c.held} defence held`}>
      {["planted", "wiped", "turned_back", "held"].map((k) => (
        <i key={k} style={{ width: `${(100 * c[k]) / c.n}%`, background: COLOURS[k] }} />
      ))}
    </div>
  );
}

const VERDICT_WORDS = {
  "held up": "Held up: attackers won the round less often",
  "only cut plants": "Only cut plants: the round win did not clearly change",
  "went worse": "Went worse for the defence",
  "no clear effect": "No clear effect",
};
const GROUP_WORDS = { early: "early", mid: "middle", late: "late" };

// The fair test for one push: site plus time group, every team, both teams on a full buy.
function FairTable({ pooled, push }) {
  if (!pooled.fair || !pooled.rules.groups) return null;
  const group = groupOf(push.bucket, pooled.rules.groups);
  const rows = pooled.fair
    .filter((f) => f.site === push.site && f.group === group && f.verdict !== "too few rounds")
    .sort((a, b) => a.win_gap - b.win_gap);
  const near = pooled.rules.near_radius_cm / 100;
  return (
    <div className="fair">
      <h2>4. Did it stop them? The fair test for {push.site} site, {GROUP_WORDS[group]} pushes</h2>
      {push.buy !== "full" && <p className="small">This test only uses rounds where both teams had a full buy. The push you picked is not a full buy, so read it as a guide.</p>}
      {rows.length === 0 && <p className="small">No response has {pooled.rules.min_rounds} comparable rounds on both sides here. Too few rounds to tell.</p>}
      {rows.length > 0 && (
        <table>
          <thead><tr><th>Response</th><th>Rounds, with against without</th><th>Attacker round wins</th><th>Plants</th><th>Verdict</th></tr></thead>
          <tbody>
            {rows.map((f) => (
              <tr key={f.response} className={f.verdict === "no clear effect" ? "noise" : ""}>
                <td>{f.response}</td>
                <td>{f.n_resp} against {f.n_none}</td>
                <td>{gapText(f.win_gap, f.win_range)}</td>
                <td>{gapText(f.plant_gap, f.plant_range)}</td>
                <td>{VERDICT_WORDS[f.verdict]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="small">
        Each response is compared with no response in rounds where both teams had a full buy, a living defender was
        within {near} m of the site, and the same number of players were alive on each side. Gaps are in points, with
        the range the true gap sits in 19 times out of 20. Below zero means the attackers did worse. With this many
        comparisons, one or two can pass by luck.
      </p>
    </div>
  );
}

export default function App() {
  const [pooled, setPooled] = useState(null);
  const [error, setError] = useState(null);
  const [paths, setPaths] = useState(undefined); // undefined loading, null not connected
  // ?team=ID&push=C|10|full&response=dark-cover opens the screen on one view, so a link can be shared
  const q = new URLSearchParams(window.location.search);
  const [team, setTeam] = useState(q.get("team") || "");
  const [pushKey, setPushKey] = useState(q.get("push") || "");
  const [response, setResponse] = useState(q.get("response") || "");
  const [showThin, setShowThin] = useState(false);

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
  const favourites = useMemo(() => (team ? favouritePushes(cells, team).slice(0, 6) : []), [cells, team]);
  const push = favourites.find((f) => f.key === pushKey);
  const table = useMemo(() => (push ? responsesFor(cells, push, team) : null), [cells, push, team]);

  if (error) return <main><h1>What Stopped Them</h1><p className="notice">{error}</p></main>;
  if (!pooled) return <main><h1>What Stopped Them</h1><p>Loading counts.</p></main>;

  const t = teams.find((x) => x.id === team);
  const base = table && table.rows.find((r) => r.response === "none");
  const picked = table && response && table.rows.find((r) => r.response === response);
  const line = picked || (table && { response: "any", all: table.any.all, team: table.any.team });

  return (
    <main>
      <header>
        <h1>What Stopped Them</h1>
        <p>
          Pick an opponent's favourite push and see what real teams did just before it, and what happened next.
          Map: {pooled.map}. {pooled.rounds.toLocaleString()} real rounds from {pooled.games} games,{" "}
          {pooled.rounds_with_push.toLocaleString()} with a push. Built {pooled.built}.
        </p>
      </header>
      <section className="grid">
        <div className="pick">
          <h2>1. Opponent</h2>
          <select value={team} onChange={(e) => { setTeam(e.target.value); setPushKey(""); setResponse(""); }}>
            <option value="">Choose a team</option>
            {teams.map((x) => (
              <option key={x.id} value={x.id}>{x.name} ({x.pushes} pushes)</option>
            ))}
          </select>
          {t && <p className="small">Newest round on this map: {t.newest}</p>}
          {team && <h2>2. Their most common pushes</h2>}
          {favourites.map((f) => (
            <button key={f.key} className={f.key === pushKey ? "on" : ""} onClick={() => { setPushKey(f.key); setResponse(""); }}>
              {pushLabel(f, pooled.rules.bucket_s)}<b>{f.n} rounds</b>
            </button>
          ))}
        </div>

        <MapCanvas pooled={pooled} paths={paths} push={push} response={response} />

        <div className="table">
          {!push && <p className="small">Choose a team and one of its pushes.</p>}
          {table && (
            <>
              <h2>3. What defenders cast in the {pooled.rules.response_window_s} seconds before</h2>
              <p className="small">Every team's rounds with this push, same buy type. Click a row.</p>
              <table>
                <thead><tr><th>Response</th><th>Rounds</th><th>What happened next</th><th>Planted</th><th>Attackers won</th></tr></thead>
                <tbody>
                  {table.rows.filter((r) => showThin || r.all.n >= MIN_ROUNDS || r.response === "none").map((r) => (
                    <tr key={r.response} className={r.response === response ? "on" : ""} onClick={() => setResponse(r.response === response ? "" : r.response)}>
                      <td>{r.response === "none" ? "No response" : r.response}</td>
                      <td>{r.all.n}</td>
                      <td><Bar c={r.all} /></td>
                      <td>{pct(r.all.planted, r.all.n)}%{base && r !== base && base.n ? <em> ({pct(r.all.planted, r.all.n) - pct(base.planted, base.n) > 0 ? "+" : ""}{pct(r.all.planted, r.all.n) - pct(base.planted, base.n)})</em> : null}</td>
                      <td>{pct(r.all.attackers_won, r.all.n)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <label className="small"><input type="checkbox" checked={showThin} onChange={(e) => setShowThin(e.target.checked)} /> Show responses with under {MIN_ROUNDS} rounds</label>
              {line && line.all.n > 0 && (
                <p className="line">
                  {line.response === "any" ? "On this push" : `Against ${line.response}`}, all teams planted{" "}
                  {line.all.planted} of {line.all.n} ({pct(line.all.planted, line.all.n)}%) and turned back {line.all.turned_back}.{" "}
                  {line.team.n >= 5
                    ? `${t.name} planted ${line.team.planted} of ${line.team.n} (${pct(line.team.planted, line.team.n)}%) and turned back ${line.team.turned_back}.`
                    : `${t.name} has ${line.team.n} such rounds, too few to compare.`}
                </p>
              )}
              <FairTable pooled={pooled} push={push} />
              <p className="small">
                How to read the first table: a response is any defender ability cast within {pooled.rules.response_radius_cm / 100} m of the
                site centre. The data gives where the caster stood, not where the ability landed. A round with two abilities
                counts under both. The numbers show what happened next, they do not prove the ability caused it. The number
                in brackets is the gap to rounds with no response, in points.
              </p>
            </>
          )}
        </div>
      </section>
    </main>
  );
}
