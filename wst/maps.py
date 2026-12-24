"""Map facts from valorant-api.com (public, no key): minimap transform and site centres."""
import json
import pathlib
import urllib.request

CACHE = pathlib.Path(__file__).resolve().parent / "maps.json"
URL = "https://valorant-api.com/v1/maps"


def fetch():
    """Download the map list and keep only what this project uses."""
    req = urllib.request.Request(URL, headers={"User-Agent": "map-fetch"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)["data"]
    out = {}
    for m in data:
        if not m["xMultiplier"]:
            continue
        sites = {}
        for c in m.get("callouts") or []:
            if c["regionName"] == "Site" and c["superRegionName"] in ("A", "B", "C"):
                sites[c["superRegionName"]] = [c["location"]["x"], c["location"]["y"]]
        out[m["displayName"].lower()] = {
            "xMultiplier": m["xMultiplier"], "yMultiplier": m["yMultiplier"],
            "xScalarToAdd": m["xScalarToAdd"], "yScalarToAdd": m["yScalarToAdd"],
            "displayIcon": m["displayIcon"], "sites": sites,
        }
    CACHE.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return out


def load():
    return json.loads(CACHE.read_text()) if CACHE.exists() else fetch()


def to_minimap(m, x, y):
    """Game x,y (cm) to a 0..1 spot on the minimap image. Note the swap: image x comes from game y."""
    return (y * m["xMultiplier"] + m["xScalarToAdd"], x * m["yMultiplier"] + m["yScalarToAdd"])
