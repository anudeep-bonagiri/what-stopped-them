"""The core rules: when a push reaches a site, what the defence did just before, what happened next.

Everything here is plain functions over round records, so it can be tested without any data.
Distances are game units (1 unit = 1 cm).
"""
import math

ARRIVE_RADIUS = 2200   # a push "arrives" when enough attackers stand this close to a site centre
ARRIVE_COUNT = 3       # how many living attackers make a push
ON_SITE_RADIUS = 1300  # planting ground: 99 of 100 Haven plants go down this close to the site centre
ON_SITE_COUNT = 1      # how many of the group must stand on planting ground before the push has arrived
RESPONSE_RADIUS = 4000  # defender casts this close to the site count as a response to the push
RESPONSE_WINDOW = 10   # seconds before arrival that count as "just before"
BUCKET = 10            # arrival times are grouped in 10 second steps
FULL_BUY = 19500       # team loadout value at the barrier drop, 3,900 per player. Same line for both sides
NEAR_RADIUS = 4000     # a living defender this close to the site at arrival makes the round a contested push
GROUPS = (("early", 0, 20), ("mid", 20, 40), ("late", 40, None))  # arrival time groups, seconds into the round


def near(xy, centre, radius):
    return math.hypot(xy[0] - centre[0], xy[1] - centre[1]) <= radius


def attackers_at(pos, side_of, centre, radius=ARRIVE_RADIUS):
    return sum(1 for pid, xy in pos.items() if side_of.get(pid) == "attacker" and near(xy, centre, radius))


def arrived(pos, side_of, centre):
    """ARRIVE_COUNT living attackers inside the site's radius, and ON_SITE_COUNT of them on planting ground."""
    return (attackers_at(pos, side_of, centre) >= ARRIVE_COUNT
            and attackers_at(pos, side_of, centre, ON_SITE_RADIUS) >= ON_SITE_COUNT)


def find_push(rnd, sites):
    """First moment a group has arrived at a site, see arrived(). Returns (site, t) or None."""
    stop = rnd["plant"]["t"] if rnd.get("plant") else None
    for t, pos in rnd["samples"]:
        if t < 0:
            continue
        if stop is not None and t > stop:
            break
        hit = [s for s in sites if arrived(pos, rnd["side_of"], sites[s])]
        if hit:
            return max(hit, key=lambda s: attackers_at(pos, rnd["side_of"], sites[s])), t
    return None


def nearest_site(xy, sites):
    return min(sites, key=lambda s: math.hypot(xy[0] - sites[s][0], xy[1] - sites[s][1]))


def responses(rnd, site_xy, t_arrive):
    """Abilities defenders cast near the site in the seconds before the push arrived. Caster position only."""
    out = set()
    for c in rnd["casts"]:
        if c["side"] != "defender":
            continue
        if t_arrive - RESPONSE_WINDOW <= c["t"] < t_arrive and near((c["x"], c["y"]), site_xy, RESPONSE_RADIUS):
            out.add(c["ability"])
    return sorted(out)


def went_next(rnd, site, t_arrive, sites):
    """The other site the group went to after this push: where the spike went down, or the first other site
    a group arrived at, by the same rule. None when they planted here or the push ended here."""
    plant = rnd.get("plant")
    if plant:
        spot = nearest_site((plant["x"], plant["y"]), sites)
        return None if spot == site else spot
    for t, pos in rnd["samples"]:
        if t <= t_arrive:
            continue
        for other, centre in sites.items():
            if other != site and arrived(pos, rnd["side_of"], centre):
                return other
    return None


def outcome(rnd, site, t_arrive, sites):
    """planted: spike went down on this site. turned_back: the group showed up at another site, or planted there.
    Neither, so the push ended at this site without a plant: held if the defence won the round,
    wiped if the attackers won it anyway (they killed the defence and had no need to plant)."""
    if went_next(rnd, site, t_arrive, sites):
        return "turned_back"
    if rnd.get("plant"):
        return "planted"
    return "wiped" if rnd["winner"] == "attacker" else "held"


def buy_type(loadout):
    return "full" if loadout >= FULL_BUY else "not_full"


def bucket(t):
    return int(t // BUCKET) * BUCKET


def group(t):
    """The time group of an arrival: early, mid or late."""
    for name, lo, hi in GROUPS:
        if t >= lo and (hi is None or t < hi):
            return name
    return GROUPS[0][0]


def alive_at(rnd, t):
    """Living players per side at time t: everyone on the side minus deaths so far, plus revives.
    Only players with a position somewhere in the round count. Some feeds list a sixth player
    on a team (a substitute) who never appears on the map."""
    played = {pid for _, pos in rnd["samples"] for pid in pos}
    dead = set()
    for when, pid, back in rnd.get("life") or []:
        if when > t:
            break
        (dead.discard if back else dead.add)(pid)
    out = {"attacker": 0, "defender": 0}
    for pid, side in rnd["side_of"].items():
        if pid in played and pid not in dead and side in out:
            out[side] += 1
    return out, dead


def defenders_near(rnd, centre, t, dead, radius=NEAR_RADIUS):
    """Living defenders whose last known position at time t is within radius of the site centre.
    A position sample only holds the players its event touched, so each player's last one is carried forward."""
    last = {}
    for when, pos in rnd["samples"]:
        if when > t:
            break
        last.update(pos)
    return sum(1 for pid, xy in last.items()
               if rnd["side_of"].get(pid) == "defender" and pid not in dead and near(xy, centre, radius))


def describe(rnd, sites):
    """One row per round that has a push, or None."""
    found = find_push(rnd, sites)
    if not found:
        return None
    site, t = found
    alive, dead = alive_at(rnd, t)
    after = went_next(rnd, site, t, sites)
    return {
        "series": rnd["series"], "game": rnd["game"], "round": rnd["round"], "date": rnd["date"],
        "team": rnd["attacker"]["id"], "team_name": rnd["attacker"]["name"],
        "site": site, "t": t, "bucket": bucket(t), "group": group(t),
        "buy": buy_type(rnd["attacker"]["loadout"]), "def_buy": buy_type(rnd["defender"].get("loadout", 0)),
        "att_alive": alive["attacker"], "def_alive": alive["defender"],
        "def_near": defenders_near(rnd, sites[site], t, dead),
        "responses": responses(rnd, sites[site], t) or ["none"],
        "outcome": outcome(rnd, site, t, sites),
        "attackers_won": rnd["winner"] == "attacker",
        "next": after, "next_planted": bool(after and rnd.get("plant")),
    }


def pool(rows):
    """Counts per (team, site, bucket, buy, response). A round with two abilities counts once under each."""
    cells = {}
    for r in rows:
        for resp in r["responses"] + ["any"]:
            key = (r["team"], r["site"], r["bucket"], r["buy"], resp)
            c = cells.setdefault(key, {"n": 0, "planted": 0, "turned_back": 0, "held": 0, "wiped": 0, "attackers_won": 0})
            c["n"] += 1
            c[r["outcome"]] += 1
            c["attackers_won"] += int(r["attackers_won"])
    return cells


def pool_next(rows):
    """Rounds that left for another site, per (team, site, time group, other site), and how many planted there."""
    cells = {}
    for r in rows:
        if r["next"]:
            c = cells.setdefault((r["team"], r["site"], r["group"], r["next"]), {"n": 0, "planted": 0})
            c["n"] += 1
            c["planted"] += int(r["next_planted"])
    return cells


def centroid_path(rnd, t_end, step=5):
    """Centre of the living attackers at each 5 second step, for drawing one line per round."""
    path, last_step = [], None
    for t, pos in rnd["samples"]:
        if t < 0 or t > t_end:
            continue
        pts = [xy for pid, xy in pos.items() if rnd["side_of"].get(pid) == "attacker"]
        if not pts:
            continue
        s = int(t // step)
        c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        if s == last_step:
            path[-1] = c
        else:
            path.append(c)
            last_step = s
    return path
