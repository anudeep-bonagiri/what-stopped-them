# Proof it runs live

Newest last. Each entry is a real run of the sponsor's tech in this project.
- `hack prove -- <command>` runs the command with .env.local loaded and records what it printed.
- `hack prove --saw "what you saw"` records a run only a person can do: a camera on your face, a phone, a device.

## 2026-12-23 22:38 PASS command: `make spike`
Commit: no commit yet
Exit 0 in 1 s
```
.venv/bin/python spike/spike.py
series 2972931, map haven, started 2026-09-01, Cloud9 GC vs SwimTrek Blue
rounds read: 19 (meta says 19); first real value after 0.7s
1. positions: 18 updates per player per round (median). Gap between updates: median 1.7s, 9 in 10 under 5.7s. They ride on events (ability, damage, kill), there is no steady movement stream.
2. ability casts: 423 in this map, all with a time and a caster position. 423 use the supplement's position at the cast. One cast: {'t': 28.31, 'player': '29996', 'side': 'defender', 'ability': 'fast-lane', 'x': 6794, 'y': -6777, 'exact': True}
   landing spot: not in the data. The supplement README says so in its caveats.
3. round winner: present on 19 of 19 rounds. Win types seen: ['bombDefused', 'opponentEliminated']
4. map transform: 8009 of 8009 position samples (100.0%) fall on the drawn part of the valorant-api.com minimap. Plot of one round saved to spike/out/round.png
5. volume: 396 valid finished haven games, 8137 rounds, across all teams.
RESULT: PASS
```
