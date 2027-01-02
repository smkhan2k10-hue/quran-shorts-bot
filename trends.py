"""
Quran Shorts Bot - watching what is trending, and learning from our own views
==============================================================================
No extra keys needed: it reads public YouTube pages and feeds.

1. watch_trends()  - looks at Quran videos uploaded this week on YouTube search and on
                     big Quran channels, finds WHICH VERSE each one is (by matching the
                     Arabic in the title against the Quran text) and which surahs /
                     reciters are named most. Saves trends.json.
2. update_views()  - reads the view counts of our own latest videos (channel RSS feed)
                     and remembers them in posted_log.json ("views").
3. Learner         - compares views by reciter, caption style, background theme,
                     title style and hook, and leans new videos towards what works
                     (while still trying other options 30% of the time).
Everything here is "best effort": if YouTube changes a page, the bot simply
carries on without trends.
"""
import datetime as dt
import json
import math
import random
import re
import time
import unicodedata
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
TRENDS_FILE = BASE / "trends.json"
QURAN_FILE = BASE / "data" / "quran_clean.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}

SEARCHES = ["quran recitation", "quran shorts", "beautiful quran recitation", "سورة تلاوة",
            "quran for sleep", "surah full"]
WATCH_CHANNELS = ["@quranshorts-fz5ym"]       # big Quran Shorts channel (add more handles in config.json)

SURAH_WORDS = {  # simple English spellings people use in titles -> surah number
    "fatiha": 1, "fatihah": 1, "baqarah": 2, "baqara": 2, "imran": 3, "nisa": 4, "maidah": 5, "anam": 6,
    "araf": 7, "anfal": 8, "tawbah": 9, "yunus": 10, "hud": 11, "yusuf": 12, "rad": 13, "ibrahim": 14,
    "hijr": 15, "nahl": 16, "isra": 17, "kahf": 18, "kahaf": 18, "maryam": 19, "taha": 20, "anbiya": 21,
    "hajj": 22, "muminun": 23, "nur": 24, "noor": 24, "furqan": 25, "naml": 27, "qasas": 28, "ankabut": 29,
    "rum": 30, "luqman": 31, "sajdah": 32, "ahzab": 33, "saba": 34, "fatir": 35, "yasin": 36, "yaseen": 36,
    "saffat": 37, "zumar": 39, "ghafir": 40, "fussilat": 41, "shura": 42, "zukhruf": 43, "dukhan": 44,
    "jathiyah": 45, "ahqaf": 46, "fath": 48, "hujurat": 49, "qaf": 50, "dhariyat": 51, "tur": 52,
    "najm": 53, "qamar": 54, "rahman": 55, "waqiah": 56, "waqia": 56, "hadid": 57, "hashr": 59, "saff": 61,
    "jumuah": 62, "jumah": 62, "munafiqun": 63, "taghabun": 64, "talaq": 65, "tahrim": 66, "mulk": 67,
    "qalam": 68, "haqqah": 69, "maarij": 70, "nuh": 71, "jinn": 72, "muzzammil": 73, "muddaththir": 74,
    "qiyamah": 75, "insan": 76, "mursalat": 77, "naba": 78, "naziat": 79, "abasa": 80, "takwir": 81,
    "infitar": 82, "mutaffifin": 83, "inshiqaq": 84, "buruj": 85, "tariq": 86, "ala": 87, "ghashiyah": 88,
    "fajr": 89, "balad": 90, "shams": 91, "layl": 92, "duha": 93, "duhaa": 93, "sharh": 94, "inshirah": 94,
    "tin": 95, "alaq": 96, "qadr": 97, "bayyinah": 98, "zalzalah": 99, "adiyat": 100, "qariah": 101,
    "takathur": 102, "asr": 103, "humazah": 104, "fil": 105, "quraysh": 106, "maun": 107, "kawthar": 108,
    "kafirun": 109, "nasr": 110, "masad": 111, "ikhlas": 112, "falaq": 113, "nas": 114, "naas": 114,
}
RECITER_WORDS = {"dosari": "yasser_al_dosari", "dossary": "yasser_al_dosari", "sudais": "abdul_rahman_al_sudais",
                 "ghamdi": "saad_al_ghamdi", "muaiqly": "maher_al_muaiqly", "maher": "maher_al_muaiqly",
                 "alafasy": "mishary_alafasy", "mishary": "mishary_alafasy", "luhaidan": "muhammad_al_luhaidan",
                 "abdul basit": "abdul_basit", "abdulbasit": "abdul_basit"}


def log(msg):
    print(f"[trends] {msg}", flush=True)


def get(url, **kw):
    r = requests.get(url, headers=UA, timeout=kw.pop("timeout", 25), **kw)
    r.raise_for_status()
    return r


# ----------------------------------------------------------------- Arabic matching
_HARAKAT = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")


def norm_ar(text):
    t = _HARAKAT.sub("", unicodedata.normalize("NFKC", text or ""))
    t = re.sub("[\u0622\u0623\u0625\u0671]", "\u0627", t)     # alef forms
    t = t.replace("\u0649", "\u064a").replace("\u0629", "\u0647").replace("\u0624", "\u0648").replace("\u0626", "\u064a")
    t = re.sub(r"[^\u0621-\u064a ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def quran_text():
    """All 6236 ayahs (plain Arabic). Downloaded once and kept in data/quran_clean.json."""
    if QURAN_FILE.exists():
        return json.loads(QURAN_FILE.read_text(encoding="utf-8"))
    log("Downloading the Quran text once (for recognising verses in titles)...")
    data = get("https://api.alquran.cloud/v1/quran/quran-simple-clean", timeout=60).json()
    rows = [[s["number"], a["numberInSurah"], a["text"]] for s in data["data"]["surahs"] for a in s["ayahs"]]
    QURAN_FILE.parent.mkdir(exist_ok=True)
    QURAN_FILE.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return rows


class VerseFinder:
    N = 4  # how many words in a row must match

    def __init__(self):
        self.index = {}
        for s, a, txt in quran_text():
            w = norm_ar(txt).split()
            for i in range(len(w) - self.N + 1):
                self.index.setdefault(" ".join(w[i:i + self.N]), set()).add((s, a))

    def find(self, title):
        """(surah, ayah) whose words appear in the title, or None."""
        w = norm_ar(title).split()
        votes = {}
        for i in range(len(w) - self.N + 1):
            hits = self.index.get(" ".join(w[i:i + self.N]), ())
            if 0 < len(hits) <= 3:                  # skip very common phrases
                for hit in hits:
                    votes[hit] = votes.get(hit, 0) + (2 if len(hits) == 1 else 1)
        if not votes:
            return None
        best, v = max(votes.items(), key=lambda x: x[1])
        return best if v >= 2 else None


# ----------------------------------------------------------------- reading YouTube
def parse_views(text):
    m = re.search(r"([\d.,]+)\s*([KMB]?)\s*views", text or "", re.I)
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    return int(n * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2).upper()])


def _initial_data(html):
    m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});</script>", html, re.S) or \
        re.search(r"ytInitialData\"\]\s*=\s*(\{.*?\});", html, re.S)
    return json.loads(m.group(1)) if m else {}


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def _texts(o):
    for d in _walk(o):
        for k in ("simpleText", "text", "content", "label"):
            v = d.get(k)
            if isinstance(v, str):
                yield v


def search_videos(query):
    """Videos from YouTube search, filtered to 'this week'. Returns [(id, title, views)]."""
    html = get("https://www.youtube.com/results", params={"search_query": query, "sp": "EgIIAw=="}).text
    data = _initial_data(html)
    out, seen = [], set()
    for d in _walk(data):
        vid = d.get("videoId")
        if not isinstance(vid, str) or vid in seen:
            continue
        texts = list(_texts(d))
        if not texts:
            continue
        views = next((v for v in (parse_views(t) for t in texts) if v), None)
        title = next((t for t in texts if len(t) > 12 and "views" not in t.lower()), "")
        if views and title:
            seen.add(vid)
            out.append((vid, title, views))
    return out


def channel_id(handle):
    html = get(f"https://www.youtube.com/{handle}").text
    m = re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"', html) or \
        re.search(r"youtube\.com/channel/(UC[\w-]{22})", html)
    return m.group(1) if m else None


def channel_pages(cid):
    """Backup when the RSS feed is busy: read the channel's Shorts and Videos pages."""
    out, seen = [], set()
    for tab in ("shorts", "videos"):
        try:
            data = _initial_data(get(f"https://www.youtube.com/channel/{cid}/{tab}").text)
        except Exception:
            continue
        for d in _walk(data):
            vid = d.get("videoId")
            if not isinstance(vid, str) or vid in seen:
                continue
            texts = list(_texts(d))
            views = next((v for v in (parse_views(t) for t in texts) if v), None)
            if views:
                seen.add(vid)
                title = next((t for t in texts if len(t) > 8 and "views" not in t.lower()), "")
                out.append({"id": vid, "title": title, "views": views, "published": ""})
    return out


def channel_feed(cid):
    """Latest uploads with views: public RSS feed (3 tries), then the channel pages."""
    xml = None
    for attempt in range(3):
        try:
            xml = get(f"https://www.youtube.com/feeds/videos.xml", params={"channel_id": cid}).text
            break
        except Exception:
            time.sleep(3 * (attempt + 1))
    if xml is None:
        return channel_pages(cid)
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
        vid = re.search(r"<yt:videoId>(.*?)</yt:videoId>", entry)
        title = re.search(r"<title>(.*?)</title>", entry, re.S)
        views = re.search(r'<media:statistics views="(\d+)"', entry)
        pub = re.search(r"<published>(.*?)</published>", entry)
        if vid and views:
            out.append({"id": vid.group(1), "title": (title.group(1) if title else ""),
                        "views": int(views.group(1)), "published": pub.group(1) if pub else ""})
    if not any(v["views"] for v in out):
        out = channel_pages(cid) or out
    return out


# ----------------------------------------------------------------- 1. trends
def watch_trends(cfg, max_age_hours=20):
    """Refresh trends.json (at most every max_age_hours). Returns the trends dict."""
    old = {}
    if TRENDS_FILE.exists():
        try:
            old = json.loads(TRENDS_FILE.read_text(encoding="utf-8"))
            age = dt.datetime.utcnow() - dt.datetime.fromisoformat(old.get("updated", "2000-01-01T00:00:00"))
            if age.total_seconds() < max_age_hours * 3600:
                log(f"Using trends from {old['updated']} UTC.")
                return old
        except Exception:
            old = {}
    videos = []
    for q in cfg.get("trend_searches", SEARCHES):
        try:
            found = search_videos(q)
            log(f"Search '{q}': {len(found)} videos this week")
            videos += found
        except Exception as e:
            log(f"Search '{q}' failed ({e})")
        time.sleep(1.5)
    for handle in cfg.get("trend_channels", WATCH_CHANNELS):
        try:
            cid = channel_id(handle)
            feed = channel_feed(cid) if cid else []
            videos += [(v["id"], v["title"], v["views"]) for v in feed]
            log(f"Channel {handle}: {len(feed)} recent videos")
        except Exception as e:
            log(f"Channel {handle} failed ({e})")
    if not videos:
        log("No trend data this time - keeping the last trends.")
        return old
    uniq = {v[0]: v for v in videos}.values()
    finder = None
    try:
        finder = VerseFinder()
    except Exception as e:
        log(f"Quran text not available ({e}); verse matching skipped.")
    verses, surahs, reciters = {}, {}, {}
    for vid, title, views in uniq:
        w = math.log10(max(views, 10))                     # 1k views = 3, 1M views = 6
        low = title.lower().replace("-", " ").replace("'", "")
        for word, num in SURAH_WORDS.items():
            if re.search(rf"\b(al |an |ar |as |at |ad |ash |az )?{word}\b", low):
                surahs[str(num)] = surahs.get(str(num), 0) + w
        for word, key in RECITER_WORDS.items():
            if word in low:
                reciters[key] = reciters.get(key, 0) + w
        if finder:
            hit = finder.find(title)
            if hit:
                k = f"{hit[0]}:{hit[1]}"
                if k not in verses or verses[k][0] < w:
                    verses[k] = (w, title[:80], views)
    top = sorted(verses.items(), key=lambda x: -x[1][0])[:40]
    result = {
        "updated": dt.datetime.utcnow().isoformat(timespec="seconds"),
        "videos_checked": len(list(uniq)),
        "verses": [[int(k.split(":")[0]), int(k.split(":")[1]), round(v[0], 2), v[2], v[1]] for k, v in top],
        "surahs": {k: round(v, 2) for k, v in sorted(surahs.items(), key=lambda x: -x[1])[:30]},
        "reciters": {k: round(v, 2) for k, v in reciters.items()},
    }
    TRENDS_FILE.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Trends saved: {len(result['verses'])} trending verses recognised, "
        f"top surahs {list(result['surahs'])[:5]}")
    return result


# ----------------------------------------------------------------- 2. our own views
def update_views(cfg, plog):
    handle = cfg.get("channel_handle", "@the_quran_hub")
    try:
        cid = plog.get("channel_id") or channel_id(handle)
        if not cid:
            raise RuntimeError("channel not found")
        plog["channel_id"] = cid
        feed = channel_feed(cid)
    except Exception as e:
        log(f"Could not read our channel's views ({e}).")
        return
    views = plog.setdefault("views", {})
    for v in feed:
        views[v["id"]] = v["views"]
    log(f"Our channel: views updated for {len(feed)} recent videos.")


# ----------------------------------------------------------------- 3. learner
class Learner:
    """Which choices get more views? Uses log(views) per video, grouped by each setting."""

    def __init__(self, plog, kind="short", min_age_hours=24):
        self.stats = {}
        views = plog.get("views", {})
        now = dt.datetime.utcnow()
        seen = set()
        for p in plog.get("posted", []):
            vid = p.get("video_id")
            if not vid or vid in seen or vid not in views or p.get("kind", "short") != kind:
                continue
            try:
                age = (now - dt.datetime.fromisoformat(p["date"].rstrip("Z"))).total_seconds() / 3600
            except Exception:
                continue
            if age < min_age_hours:
                continue                                    # too new to judge
            seen.add(vid)
            score = math.log10(views[vid] + 10)
            for attr in ("reciter", "style", "theme", "title_style", "hooked"):
                if attr in p:
                    self.stats.setdefault(attr, {}).setdefault(str(p[attr]), []).append(score)
        self.n = len(seen)

    def score(self, attr, value):
        groups = self.stats.get(attr, {})
        allv = [x for v in groups.values() for x in v]
        if not allv:
            return 0.0
        mean = sum(allv) / len(allv)
        vals = groups.get(str(value), [])
        k = 2.0                                           # small groups are pulled towards the average
        return (sum(vals) + k * mean) / (len(vals) + k) - mean

    def choose(self, attr, options, explore=0.3, rng=random):
        options = list(options)
        if not options:
            return None
        if rng.random() < explore or not self.stats.get(attr):
            return rng.choice(options)
        weights = [math.exp(self.score(attr, o) * 4) for o in options]
        return rng.choices(options, weights=weights)[0]

    def report(self):
        lines = [f"Learning from {self.n} of our videos:"]
        for attr, groups in self.stats.items():
            best = sorted(groups, key=lambda v: -self.score(attr, v))[:3]
            lines.append(f"  best {attr}: " + ", ".join(f"{b} ({len(groups[b])} videos)" for b in best))
        return "\n".join(lines)


if __name__ == "__main__":          # python trends.py  -> refresh and print trends
    t = watch_trends({}, max_age_hours=0)
    print(json.dumps({k: t.get(k) for k in ("videos_checked", "surahs", "reciters")}, indent=1, ensure_ascii=False))
    for v in t.get("verses", [])[:15]:
        print(v)
