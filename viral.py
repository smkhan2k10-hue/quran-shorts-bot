"""
Quran Shorts Bot - what makes a Short travel
=============================================
* POWERFUL: short, well-known verses that people share the most (life guidance,
  comfort, duas). Each has a gentle hook line shown in the first seconds.
* Title styles the bot can try. trends.py measures which ones get more views.

Hooks describe the topic of the verse; they are NOT a translation.
The real English translation (Sahih International) is always shown under the Arabic.
"""
import random
import re

# (surah, first ayah, last ayah, hook line)
POWERFUL = [
    (2, 286, 286, "When life feels too heavy..."),
    (2, 216, 216, "When things don't go your way"),
    (2, 152, 152, "Allah's promise to you"),
    (2, 153, 153, "When you need strength"),
    (2, 155, 157, "Every test has a reward"),
    (2, 186, 186, "Allah is closer than you think"),
    (2, 255, 255, "The greatest verse of the Quran"),
    (2, 201, 201, "The best dua for both worlds"),
    (2, 195, 195, "Allah loves those who do good"),
    (2, 214, 214, "Allah's help is near"),
    (2, 45, 45, "The key to getting through anything"),
    (3, 8, 8, "A dua to keep your heart firm"),
    (3, 139, 139, "Don't lose hope"),
    (3, 159, 159, "Put your trust in Allah"),
    (3, 173, 173, "Allah is enough for us"),
    (3, 185, 185, "A reminder for all of us"),
    (3, 26, 27, "Everything is in Allah's hands"),
    (3, 135, 135, "After you make a mistake..."),
    (3, 190, 191, "Look at the sky tonight"),
    (6, 59, 59, "Nothing is hidden from Allah"),
    (8, 30, 30, "When people plan against you"),
    (8, 46, 46, "Allah is with the patient"),
    (9, 40, 40, "Don't be sad, Allah is with us"),
    (9, 51, 51, "Nothing happens without Allah's will"),
    (10, 62, 62, "No fear, no sadness"),
    (11, 88, 88, "My success is only through Allah"),
    (12, 86, 86, "When no one understands your pain"),
    (12, 87, 87, "Never give up on Allah's mercy"),
    (13, 28, 28, "Looking for peace of mind?"),
    (14, 7, 7, "The secret to more blessings"),
    (14, 40, 41, "A dua for you and your parents"),
    (15, 97, 99, "When people's words hurt you"),
    (16, 97, 97, "The promise of a good life"),
    (17, 23, 24, "How Allah tells us to treat our parents"),
    (17, 32, 32, "A clear command from Allah"),
    (18, 10, 10, "A dua for guidance"),
    (20, 25, 28, "Say this before a hard day"),
    (20, 46, 46, "Allah hears and sees you"),
    (20, 124, 124, "Why life can feel empty"),
    (21, 83, 83, "The dua of Prophet Ayyub in hardship"),
    (21, 87, 87, "The dua that saved Prophet Yunus"),
    (23, 118, 118, "Ask Allah for mercy"),
    (25, 63, 63, "The servants of the Most Merciful"),
    (25, 74, 74, "A dua for your family"),
    (28, 24, 24, "A dua for when you need help"),
    (29, 2, 2, "Why we are tested"),
    (29, 69, 69, "Allah guides those who strive"),
    (30, 21, 21, "What marriage is meant to be"),
    (33, 56, 56, "Send blessings on the Prophet"),
    (39, 53, 53, "No sin is too big for Allah's mercy"),
    (40, 60, 60, "Allah wants you to ask Him"),
    (47, 7, 7, "Help Allah's cause and He will help you"),
    (49, 12, 12, "Before you speak about someone..."),
    (49, 13, 13, "What really matters to Allah"),
    (50, 16, 16, "Closer than your own heartbeat"),
    (55, 13, 13, "Which favours will you deny?"),
    (57, 4, 4, "He is with you wherever you are"),
    (64, 11, 11, "Nothing reaches you by accident"),
    (65, 2, 3, "Worried about the future?"),
    (71, 10, 12, "What happens when you seek forgiveness"),
    (93, 3, 5, "Feeling forgotten?"),
    (94, 5, 6, "Hard times won't last"),
    (103, 1, 3, "All of life in three verses"),
    (112, 1, 4, "Equal to a third of the Quran"),
    (1, 1, 7, "The greatest surah"),
]

TITLE_STYLES = ["hook", "arabic", "meaning"]


def arabic_excerpt(arabic, max_words=8):
    words = [w for w in arabic.split() if w]
    out = " ".join(words[:max_words])
    return out + (" ..." if len(words) > max_words else "")


def short_meaning(english, max_chars=60):
    """First clause of the translation, for the 'meaning' title style."""
    t = re.sub(r"\s+", " ", english).strip().strip('"')
    cut = re.split(r"(?<=[.;:!?])\s", t)[0]
    if len(cut) > max_chars:
        cut = cut[:max_chars].rsplit(" ", 1)[0] + "..."
    return cut.rstrip(",")


def make_title(style, surah_name, ref, reciter, hook=None, arabic="", english=""):
    tail = " #shorts #quran"
    if style == "hook" and hook:
        t = f"{hook} | Surah {surah_name} {ref}"
    elif style == "arabic" and arabic:
        t = f"{arabic_excerpt(arabic)} | {surah_name} {ref}"
    elif english:
        t = f"\"{short_meaning(english)}\" | Quran {ref}"
    else:
        t = f"Surah {surah_name} {ref} | {reciter}"
    if len(t) + len(tail) > 100:
        t = t[:100 - len(tail) - 3].rstrip() + "..."
    return t + tail


def pick_powerful(plog, trends, recent_days_block=45, rng=random):
    """A powerful verse that wasn't posted in the last few weeks.
    Verses that trend on other channels right now come first."""
    import datetime as dt
    now = dt.datetime.utcnow()
    recent = set()
    for p in plog.get("posted", []):
        try:
            d = dt.datetime.fromisoformat(p["date"].rstrip("Z"))
        except Exception:
            continue
        if (now - d).days < recent_days_block:
            recent.add((p["surah"], p["ayah"]))
    hot = {(s, a): sc for s, a, sc, *_ in (trends or {}).get("verses", [])}
    choices = []
    for s, a1, a2, hook in POWERFUL:
        if any((s, a) in recent for a in range(a1, a2 + 1)):
            continue
        score = max([hot.get((s, a), 0) for a in range(a1, a2 + 1)] + [0])
        surah_boost = (trends or {}).get("surahs", {}).get(str(s), 0)
        choices.append((score * 3 + surah_boost + rng.random(), (s, a1, a2, hook)))
    # trending verses that are not in our list (titled with the Arabic)
    for (s, a), sc in sorted(hot.items(), key=lambda x: -x[1])[:10]:
        if (s, a) not in recent and not any(p[0] == s and p[1] <= a <= p[2] for p in POWERFUL):
            choices.append((sc * 3 + rng.random(), (s, a, a, None)))
    choices.sort(key=lambda x: -x[0])
    return [c[1] for c in choices]
