"""
Quran Shorts Bot - long-form videos (16:9, full surahs)
=======================================================
Twice a day (see .github/workflows/long.yml) the bot posts one full surah:
  * audio: the reciter's full-surah recording from mp3quran.net with exact verse timings
  * picture: 1920x1080, bright nature backgrounds (3 clips that change), the Arabic verse,
    the English translation, "Ayah 12 / 83", a progress line and the LIKE · SUBSCRIBE bar
  * YouTube chapters in the description and a custom thumbnail
  * Friday morning = Surah Al-Kahf. Night slot = "Quran for sleep" title.
"""
import datetime as dt
import json
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

LW, LH, LFPS = 1920, 1080, 30

# Surahs people listen to in full (popular long-form searches). Length depends on the reciter.
LONG_SURAHS = [18, 36, 55, 67, 56, 19, 12, 32, 78, 20, 25, 23, 24, 48, 59, 71, 73, 76, 50, 53, 54,
               57, 62, 64, 44, 31, 30, 14, 13, 10, 11, 15, 17, 21, 22, 27, 28, 29, 33, 34, 35, 37, 38,
               39, 40, 41, 42, 43, 45, 46, 47, 49, 51, 52, 58, 60, 61, 63, 65, 66, 68, 69, 70, 72, 74,
               75, 77, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
NIGHT_FAVOURITES = [67, 32, 36, 55, 56, 73, 19, 78]      # commonly recited / listened to at night


def chicago_now():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("America/Chicago"))
    except Exception:
        return dt.datetime.utcnow() - dt.timedelta(hours=6)


def pick_surah(plog, trend, slot, rng=random):
    now = dt.datetime.utcnow()
    recent = {}
    for p in plog.get("long_posted", []):
        try:
            recent[p["surah"]] = (now - dt.datetime.fromisoformat(p["date"].rstrip("Z"))).days
        except Exception:
            pass
    local = chicago_now()
    if slot == "day" and local.weekday() == 4 and recent.get(18, 99) >= 5:
        return [18]                                   # Friday: Surah Al-Kahf
    hot = (trend or {}).get("surahs", {})
    scored = []
    for s in LONG_SURAHS:
        if recent.get(s, 999) < 21:                   # not the same surah within 3 weeks
            continue
        sc = hot.get(str(s), 0) + rng.random() * 3
        if slot == "night" and s in NIGHT_FAVOURITES:
            sc += 4
        if s in (18, 36, 55, 67, 56, 19, 12):         # the most searched full surahs
            sc += 2
        scored.append((sc, s))
    scored.sort(reverse=True)
    return [s for _, s in scored] or LONG_SURAHS[:]


def surah_text(ub, surah):
    data = ub.http_get(f"https://api.alquran.cloud/v1/surah/{surah}/editions/quran-uthmani,en.sahih").json()["data"]
    ar, en = data[0], data[1]
    ayahs = []
    for a, e in zip(ar["ayahs"], en["ayahs"]):
        n = a["numberInSurah"]
        ayahs.append({"ayah": n, "arabic": ub.strip_basmala(a["text"].strip(), surah, n),
                      "english": ub._clean_translation(e["text"])})
    return ar.get("name", ""), ayahs


def timings(ub, reciter_key, surah):
    read_id, folder = ub.RECITERS[reciter_key]["mp3quran"]
    t = ub.http_get("https://mp3quran.net/api/v3/ayat_timing", params={"surah": surah, "read": read_id}).json()
    rows = sorted(((int(x["ayah"]), x["start_time"] / 1000.0, x["end_time"] / 1000.0) for x in t), key=lambda r: r[0])
    return f"{folder}{surah:03d}.mp3", rows


# ----------------------------------------------------------------- pictures
def _panel(img, box, alpha=110, blur=40, radius=70):
    p = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(p).rounded_rectangle(box, radius=radius, fill=(0, 0, 0, alpha))
    img.alpha_composite(p.filter(ImageFilter.GaussianBlur(blur)))


def page_png(ub, path, surah, reciter, ayah, total, words, english, accent):
    img = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    arabic_font = "AmiriQuran-Regular.ttf" if ub.USE_RAQM else "Amiri-Regular.ttf"
    afont, alines, ah = ub.fit_words(d, words, arabic_font, 1640, 470, 92, 40, 1.75, arabic=True)
    efont, elines, eh = ub.fit_words(d, english.split(), "Lato-Regular.ttf", 1500, 220, 40, 24, 1.35)
    alines = [" ".join(l) for l in alines]
    elines = [" ".join(l) for l in elines]
    gap = int(afont.size * 0.9)              # room for the marks under the Arabic letters
    block = len(alines) * ah + gap + len(elines) * eh
    top = 190 + max(0, (760 - block) // 2)
    _panel(img, [120, top - 60, LW - 120, top + block + 40])
    ub.draw_lines_with_shadow(img, alines, afont, top, ah, (255, 255, 255, 255), arabic=True)
    ub.draw_lines_with_shadow(img, elines, efont, top + len(alines) * ah + gap, eh, (232, 232, 232, 255))
    # header (left), ayah counter (right), subscribe bar (top centre), progress line (bottom)
    _panel(img, [30, 20, 760, 150], alpha=90, blur=25, radius=40)
    d.text((70, 42), f"Surah {ub.SURAH_NAMES[surah - 1]}", font=ub.font("Lato-Bold.ttf", 46), fill=accent + (255,))
    d.text((72, 100), f"Recited by {reciter}", font=ub.font("Lato-Italic.ttf", 30), fill=(238, 238, 238, 235))
    cnt = f"Ayah {ayah} / {total}" if ayah else "Bismillah"
    cf = ub.font("Lato-Bold.ttf", 34)
    cw = ub.text_width(d, cnt, cf)
    _panel(img, [LW - cw - 130, 30, LW - 30, 130], alpha=90, blur=20, radius=40)
    d.text((LW - cw - 80, 58), cnt, font=cf, fill=(245, 240, 225, 255))
    ub.draw_subscribe_bar(img, LW // 2, 48, 0.9, ub.GOLD)
    frac = (ayah or 0) / max(1, total)
    d.rounded_rectangle([120, LH - 34, LW - 120, LH - 28], radius=3, fill=(255, 255, 255, 70))
    d.rounded_rectangle([120, LH - 34, 120 + int((LW - 240) * frac), LH - 28], radius=3, fill=accent + (235,))
    img.save(path)


def title_png(ub, path, surah, arabic_name, reciter, accent):
    img = Image.new("RGBA", (LW, LH), (0, 0, 0, 0))
    _panel(img, [360, 280, LW - 360, 800], alpha=120)
    ar_font = ub.font("AmiriQuran-Regular.ttf" if ub.USE_RAQM else "Amiri-Regular.ttf", 120)
    ub.draw_lines_with_shadow(img, [arabic_name], ar_font, 235, 170, accent + (255,), arabic=True)
    ub.draw_lines_with_shadow(img, [f"Surah {ub.SURAH_NAMES[surah - 1]}"], ub.font("Lato-Bold.ttf", 76), 535, 90,
                              (255, 255, 255, 255))
    ub.draw_lines_with_shadow(img, [f"Recited by {reciter}"], ub.font("Lato-Italic.ttf", 44), 640, 60,
                              (235, 235, 235, 240))
    ub.draw_subscribe_bar(img, LW // 2, 735, 1.0, ub.GOLD)
    img.save(path)


def thumbnail(ub, bg_path, fix, out, surah, arabic_name, reciter, night):
    frame = Path(out).with_suffix(".bg.jpg")
    src = ["-f", "lavfi", "-i", "color=c=0x2a6f97:s=1280x720"] if not bg_path else ["-ss", "3", "-i", bg_path]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, "-frames:v", "1",
                    "-vf", f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,{fix}", str(frame)],
                   check=True)
    img = Image.open(frame).convert("RGBA")
    shade = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shade).rectangle([0, 0, 1280, 720], fill=(0, 0, 0, 70))
    img.alpha_composite(shade)
    _panel(img, [90, 120, 1190, 600], alpha=130, blur=30)
    ar = ub.font("AmiriQuran-Regular.ttf" if ub.USE_RAQM else "Amiri-Regular.ttf", 110)
    ub.draw_lines_with_shadow(img, [arabic_name], ar, 95, 150, ub.GOLD + (255,), arabic=True)
    name = f"Surah {ub.SURAH_NAMES[surah - 1]}"
    fnt, lines, lh = ub.fit_words(ImageDraw.Draw(img), name.split(), "Lato-Bold.ttf", 1050, 110, 96, 50, 1.1)
    ub.draw_lines_with_shadow(img, [" ".join(l) for l in lines], fnt, 335, lh, (255, 255, 255, 255))
    ub.draw_lines_with_shadow(img, [reciter], ub.font("Lato-Italic.ttf", 48), 450, 60, (240, 240, 240, 255))
    tag = "FOR SLEEP" if night else "FULL SURAH"
    d = ImageDraw.Draw(img)
    tf = ub.font("Lato-Bold.ttf", 40)
    tw = ub.text_width(d, tag, tf)
    d.rounded_rectangle([640 - tw // 2 - 30, 530, 640 + tw // 2 + 30, 590], radius=30, fill=ub.GOLD + (255,))
    d.text((640 - tw // 2, 537), tag, font=tf, fill=(25, 25, 25, 255))
    img.convert("RGB").save(out, quality=92)
    return out


# ----------------------------------------------------------------- background (3 clips that change)
def backgrounds(ub, cfg, plog, learner, workdir, count=3):
    dark = float(cfg.get("overlay_darkness", 0.18))
    look = f"drawbox=x=0:y=0:w=iw:h=ih:color=black@{dark}:t=fill,vignette=PI/6"
    themes = cfg.get("background_themes") or ub.DEFAULT_CONFIG["background_themes"]
    used = set(plog.get("backgrounds", [])[-80:])
    clips, infos = [], []
    for k in range(count):
        theme = learner.choose("theme", themes)
        path, info = ub.fetch_background(cfg, used, workdir, orientation="landscape", name=f"bg{k}", theme=theme)
        if not path:
            break
        used.add(info["id"])
        out = Path(workdir) / f"bgn{k}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "2", "-i", path, "-t", "24", "-an",
                        "-vf", f"scale={LW}:{LH}:force_original_aspect_ratio=increase,crop={LW}:{LH},setsar=1,"
                               f"fps={LFPS},{info['fix']},{look},format=yuv420p",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "16", str(out)], check=True)
        clips.append(str(out))
        infos.append(info)
    if not clips:
        return None, []
    if len(clips) == 1:
        return clips[0], infos
    # join with soft 2-second cross-fades into one loop
    joined = Path(workdir) / "bg_loop.mp4"
    inputs, chain, last, offset = [], [], "[0:v]", 0.0
    for c in clips:
        inputs += ["-i", c]
    for k in range(1, len(clips)):
        offset += 24 - 2
        chain.append(f"{last}[{k}:v]xfade=transition=fade:duration=2:offset={offset:.1f}[x{k}]")
        last = f"[x{k}]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(chain),
                    "-map", last, "-c:v", "libx264", "-preset", "fast", "-crf", "16", str(joined)], check=True)
    return str(joined), infos


# ----------------------------------------------------------------- main
def make_long(cfg, plog, args, trend, learner, ub):
    slot = args.slot or ("night" if chicago_now().hour >= 17 or chicago_now().hour < 3 else "day")
    max_min = float(cfg.get("long_max_minutes", 60))
    workdir = tempfile.mkdtemp(prefix="quranlong_")
    ub.OUTPUT_DIR.mkdir(exist_ok=True)
    try:
        choice = None
        for surah in ([int(args.surah)] if args.surah else pick_surah(plog, trend, slot))[:12]:
            reciters = [args.reciter] if args.reciter and args.reciter != "random" else \
                [learner.choose("reciter", list(ub.RECITERS)) for _ in range(3)]
            for rk in dict.fromkeys(reciters):
                try:
                    url, rows = timings(ub, rk, surah)
                except Exception as e:
                    ub.log(f"No verse timings for {surah} / {rk} ({e})")
                    continue
                length = rows[-1][2] if rows else 0
                if not rows or length > max_min * 60 or length < 120:
                    ub.log(f"Surah {surah} by {rk}: {length / 60:.1f} min - outside 2-{max_min:.0f} min, skipping.")
                    continue
                choice = (surah, rk, url, rows, length)
                break
            if choice:
                break
        if not choice:
            raise SystemExit("No surah fits the long-video length limit.")
        surah, rk, url, rows, length = choice
        reciter = ub.RECITERS[rk]["name"]
        ub.log(f"Long video ({slot}): Surah {ub.SURAH_NAMES[surah - 1]} by {reciter}, {length / 60:.1f} min")
        if args.preview_minutes:
            length = min(length, args.preview_minutes * 60)
            ub.log(f"Preview: only the first {length / 60:.1f} minutes.")

        arabic_name, ayahs = surah_text(ub, surah)
        by_n = {a["ayah"]: a for a in ayahs}
        accent = ub.GOLD
        audio = Path(workdir) / "surah.mp3"
        ub.download(url, audio)
        real_len = ub.ffprobe_duration(audio)
        length = min(length, real_len)

        # pictures with how long each stays on screen
        pages = []
        first_start = next((st for n, st, en in rows if n >= 1), 0)
        tp = Path(workdir) / "p_title.png"
        title_png(ub, tp, surah, arabic_name, reciter, accent)
        pages.append((tp, max(0.5, first_start)))
        verse_rows = [r for r in rows if r[0] >= 1 and r[1] < length]
        for i, (n, st, en) in enumerate(verse_rows):
            nxt = verse_rows[i + 1][1] if i + 1 < len(verse_rows) else length
            a = by_n.get(n)
            if not a:
                continue
            words = ub.arabic_words(ub.PAUSE_RE.sub("", a["arabic"]))
            parts = [words] if len(words) <= 60 else [words[:len(words) // 2], words[len(words) // 2:]]
            dur = max(0.2, min(nxt, length) - st)
            for k, part in enumerate(parts):
                p = Path(workdir) / f"p_{n:03d}_{k}.png"
                eng = a["english"] if len(parts) == 1 else (a["english"] if k == len(parts) - 1 else "")
                page_png(ub, p, surah, reciter, n, len(ayahs), part, eng, accent)
                pages.append((p, dur * len(part) / len(words)))
        lst = Path(workdir) / "pages.txt"
        lst.write_text("".join(f"file '{p.as_posix()}'\nduration {d:.3f}\n" for p, d in pages)
                       + f"file '{pages[-1][0].as_posix()}'\n", encoding="utf-8")

        bg, bg_infos = backgrounds(ub, cfg, plog, learner, workdir)
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        out = ub.OUTPUT_DIR / f"long_{surah:03d}_{stamp}.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats"]
        cmd += ["-stream_loop", "-1", "-i", bg] if bg else ["-f", "lavfi", "-i", f"color=c=0x2a6f97:s={LW}x{LH}:r={LFPS}"]
        cmd += ["-i", str(audio), "-f", "concat", "-safe", "0", "-i", str(lst)]
        fc = (f"[0:v]fps={LFPS},setsar=1[bg];"      # colours, darkening and vignette are already in the loop
              f"[2:v]fps={LFPS},format=rgba[txt];[bg][txt]overlay=0:0:eof_action=repeat:format=auto,format=yuv420p[v]")
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "1:a", "-t", f"{length:.2f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-maxrate", "9M", "-bufsize", "18M",
                "-profile:v", "high", "-tune", "film",
                "-pix_fmt", "yuv420p", "-g", str(LFPS * 4), "-r", str(LFPS),
                "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", str(out)]
        ub.log("Rendering the long video (this takes a while)...")
        subprocess.run(cmd, check=True)
        ub.log(f"Long video ready: {out} ({length / 60:.1f} min)")

        night = slot == "night"
        thumb = thumbnail(ub, bg_infos and bg or None, (bg_infos[0]["fix"] if bg_infos else "eq=saturation=1.1"),
                          ub.OUTPUT_DIR / f"long_{surah:03d}_{stamp}_thumb.jpg", surah, arabic_name, reciter, night)

        # chapters: about every 10% of the surah, at least 10 s apart (YouTube needs 0:00 first)
        def ts(sec):
            sec = int(sec)
            return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"
        chapters, last = ["0:00 Introduction & Bismillah"], 0
        step = max(1, len(verse_rows) // 10)
        for i in range(0, len(verse_rows), step):
            n, st, _ = verse_rows[i]
            if st - last >= 10 and st > 10:
                chapters.append(f"{ts(st)} Ayah {n}")
                last = st
        tpl = cfg.get("long_night_title" if night else "long_title") or "Surah {surah} Full | {reciter}"
        title = tpl.replace("{surah}", ub.SURAH_NAMES[surah - 1]).replace("{reciter}", reciter)[:100]
        credits = "\n".join(sorted({i["credit"] for i in bg_infos}))
        description = (f"Full recitation of Surah {ub.SURAH_NAMES[surah - 1]} ({arabic_name}) by {reciter}, "
                       f"with the Arabic text and English translation (Sahih International).\n"
                       + ("Listen before you sleep and let the words of Allah bring peace to your heart.\n" if night else
                          "Take a moment to listen, reflect and find peace.\n")
                       + f"\n{cfg.get('description', '')}\n\nChapters:\n" + "\n".join(chapters)
                       + f"\n\n{credits}\n\n#quran #surah{ub.SURAH_NAMES[surah - 1].replace('-', '').replace(chr(39), '').lower()} "
                         f"#quranrecitation #islam #tilawah" + (" #quranforsleep" if night else ""))
        ub.log(f"Title: {title}")
        upload = cfg.get("upload_enabled", True) and not args.no_upload
        if not upload:
            ub.log("Test mode: long video NOT uploaded.")
            shutil.copy(thumb, ub.OUTPUT_DIR / "latest_long_thumb.jpg")
            return
        tags = ["quran", "quran recitation", f"surah {ub.SURAH_NAMES[surah - 1]}", reciter, "full surah",
                "quran with english translation", "tilawah", "islam"] + (["quran for sleep"] if night else [])
        vid = ub.upload_to_youtube(out, title, description, tags, cfg.get("privacy_status", "public"),
                                   cfg.get("category_id", "22"))
        ub.log(f"Uploaded! https://youtube.com/watch?v={vid}")
        try:
            set_thumbnail(vid, thumb)
            ub.log("Custom thumbnail set.")
        except Exception as e:
            ub.log(f"Thumbnail not set ({str(e)[:150]}). Custom thumbnails need a phone-verified channel.")
        today = dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"
        plog.setdefault("long_posted", []).append({"surah": surah, "reciter": rk, "video_id": vid, "date": today,
                                                   "slot": slot, "minutes": round(length / 60, 1)})
        plog["posted"].append({"surah": surah, "ayah": 0, "reciter": rk, "video_id": vid, "date": today,
                               "kind": "long", "theme": bg_infos[0]["theme"] if bg_infos else "", "slot": slot})
        plog.setdefault("backgrounds", []).extend(i["id"] for i in bg_infos)
        ub.save_posted_log(plog)
        ub.log("posted_log.json updated.")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def set_thumbnail(video_id, path):
    import os
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(None, refresh_token=os.getenv("YT_REFRESH_TOKEN"), client_id=os.getenv("YT_CLIENT_ID"),
                        client_secret=os.getenv("YT_CLIENT_SECRET"), token_uri="https://oauth2.googleapis.com/token",
                        scopes=["https://www.googleapis.com/auth/youtube.upload"])
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    yt.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(path), mimetype="image/jpeg")).execute()
