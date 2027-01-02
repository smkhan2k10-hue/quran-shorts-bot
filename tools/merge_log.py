"""Merge two copies of posted_log.json (ours + the one on GitHub) so two bots running at the
same time never lose each other's entries.  Usage: python tools/merge_log.py ours.json theirs.json"""
import json
import sys

ours_p, theirs_p = sys.argv[1], sys.argv[2]
ours = json.load(open(ours_p, encoding="utf-8"))
try:
    theirs = json.load(open(theirs_p, encoding="utf-8"))
except Exception:
    theirs = {}


def union(a, b, key):
    seen, out = set(), []
    for x in (b or []) + (a or []):
        k = key(x)
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


m = dict(theirs)
m.update({k: v for k, v in ours.items() if k not in ("posted", "famous_used", "backgrounds", "long_posted", "views")})
m["posted"] = union(ours.get("posted"), theirs.get("posted"),
                    lambda x: (x.get("surah"), x.get("ayah"), x.get("video_id"), x.get("date")))
m["posted"].sort(key=lambda x: x.get("date", ""))
m["famous_used"] = union(ours.get("famous_used"), theirs.get("famous_used"), lambda x: tuple(x))
m["backgrounds"] = union(ours.get("backgrounds"), theirs.get("backgrounds"), lambda x: x)
m["long_posted"] = union(ours.get("long_posted"), theirs.get("long_posted"), lambda x: x.get("video_id"))
views = dict(theirs.get("views", {}))
for k, v in ours.get("views", {}).items():
    views[k] = max(v, views.get(k, 0))
m["views"] = views
json.dump(m, open(ours_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"merged: {len(m['posted'])} posted entries")
