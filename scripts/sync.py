#!/usr/bin/env python3
"""
Fares portfolio: Google Drive -> website video sync.

Runs inside GitHub Actions (see .github/workflows/sync.yml):
  1. Reads the list of videos from your Apps Script web app (APPS_SCRIPT_URL).
  2. Downloads every new or changed video from Drive.
  3. Encodes three web files per video with ffmpeg:
       media/<id>.mp4    full video, H.264, max 1280 px, under 24 MB
       media/<id>-p.mp4  6-second silent preview loop for hover and backgrounds
       media/<id>.jpg    poster frame
  4. Writes data/videos.json, which the website reads.
Videos removed from Drive are removed from the site.
"""
import datetime
import http.cookiejar
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MEDIA = os.path.join(ROOT, "media")
MANIFEST = os.path.join(ROOT, "data", "videos.json")
MAX_BYTES = 24 * 1024 * 1024  # Cloudflare Pages allows 25 MiB per file
UA = "Mozilla/5.0 (fares-portfolio-sync)"
SCALE = "scale='if(gte(iw,ih),min({n},iw),-2)':'if(gte(iw,ih),-2,min({n},ih))':flags=lanczos"


def log(*a):
    print(*a, flush=True)


def fetch_list(url):
    sep = "&" if "?" in url else "?"
    req = urllib.request.Request(f"{url}{sep}t={int(time.time())}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        raw = r.read().decode("utf-8", "replace")
    try:
        data = json.loads(raw)
    except ValueError:
        sys.exit("The Apps Script URL did not return JSON. Check that the web app is deployed with access 'Anyone'.")
    if not isinstance(data.get("files"), list):
        sys.exit("The Apps Script answer has no 'files' list.")
    return data["files"]


class _Form(HTMLParser):
    def __init__(self):
        super().__init__()
        self.action, self.fields = None, {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form" and self.action is None:
            self.action = a.get("action")
        if tag == "input" and a.get("name"):
            self.fields[a["name"]] = a.get("value", "")


def download(fid, dest):
    local = os.environ.get("SYNC_LOCAL_DIR")  # used for offline testing only
    if local:
        shutil.copy(os.path.join(local, fid), dest)
        return
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", UA)]
    url = "https://drive.usercontent.google.com/download?" + urllib.parse.urlencode(
        {"id": fid, "export": "download", "confirm": "t"})
    for _ in range(3):
        with opener.open(url, timeout=300) as r:
            if "text/html" in r.headers.get("Content-Type", ""):
                # Large files get a "can't scan for viruses" page: submit its form to get the file.
                form = _Form()
                form.feed(r.read(2_000_000).decode("utf-8", "replace"))
                if form.action and form.fields:
                    url = urllib.parse.urljoin(r.geturl(), form.action) + "?" + urllib.parse.urlencode(form.fields)
                    continue
                raise RuntimeError("Drive returned a web page, not the video. Is the file shared as 'Anyone with the link'?")
            with open(dest, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
        if os.path.getsize(dest) < 10_000:
            raise RuntimeError("the downloaded file is too small to be a video")
        return
    raise RuntimeError("could not get past Drive's download page")


def ffprobe(path, args):
    out = subprocess.run(["ffprobe", "-v", "error"] + args + ["-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def video_info(path):
    j = ffprobe(path, ["-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration"])
    s = j["streams"][0]
    return int(s["width"]), int(s["height"]), float(j.get("format", {}).get("duration") or 0)


def has_audio(path):
    return bool(ffprobe(path, ["-select_streams", "a", "-show_entries", "stream=index"]).get("streams"))


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError("ffmpeg failed: " + p.stderr.strip()[-400:])


def encode(src, fid):
    _, _, dur = video_info(src)
    dur = dur if dur > 0 else 30.0
    audio = has_audio(src)
    full = os.path.join(MEDIA, fid + ".mp4")
    prev = os.path.join(MEDIA, fid + "-p.mp4")
    post = os.path.join(MEDIA, fid + ".jpg")

    # Full video: good quality, but always under the per-file size limit.
    budget = MAX_BYTES * 8 / dur - (128_000 if audio else 0)
    vb = int(max(350_000, min(4_000_000, budget * 0.9)))
    for _ in range(4):
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:v:0"]
        if audio:
            cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "128k", "-ac", "2"]
        cmd += ["-vf", SCALE.format(n=1280) + ",format=yuv420p", "-c:v", "libx264", "-preset", "slow",
                "-crf", "21", "-maxrate", str(vb), "-bufsize", str(vb * 2), "-profile:v", "high",
                "-movflags", "+faststart", full]
        run(cmd)
        if os.path.getsize(full) <= MAX_BYTES:
            break
        vb = int(vb * 0.7)

    # Preview loop: the first seconds (the hook), silent and light.
    start = 0.15 if dur > 3 else 0
    length = max(1.0, min(6.0, dur - start))
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{length:.2f}", "-i", src, "-an",
         "-vf", SCALE.format(n=720) + ",fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "slow",
         "-crf", "26", "-profile:v", "high", "-movflags", "+faststart", prev])

    # Poster frame.
    t = min(1.2, dur * 0.3)
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1",
         "-vf", SCALE.format(n=1080), "-q:v", "3", post])

    w, h, _ = video_info(full)
    return {"w": w, "h": h, "dur": round(dur, 2)}


def main():
    url = os.environ.get("APPS_SCRIPT_URL", "").strip()
    if not url:
        sys.exit("Add your Apps Script web-app URL as the APPS_SCRIPT_URL secret (see SETUP.md).")
    os.makedirs(MEDIA, exist_ok=True)
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)

    old_files = []
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as f:
            old_files = json.load(f).get("files", [])
    old = {f["id"]: f for f in old_files}

    drive = fetch_list(url)
    log(f"{len(drive)} videos in Drive.")
    out, encoded, failed = [], 0, 0
    tmp = tempfile.mkdtemp()
    for f in drive:
        fid = str(f.get("id", ""))
        if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", fid):
            continue
        sig = f"{f.get('size', '')}|{f.get('updated', '')}"
        prev = old.get(fid)
        have = all(os.path.exists(os.path.join(MEDIA, fid + s)) for s in (".mp4", "-p.mp4", ".jpg"))
        entry = {k: f.get(k, "") for k in ("id", "name", "description", "category", "created")}
        if prev and prev.get("sig") == sig and have:
            entry.update({k: prev[k] for k in ("w", "h", "dur")})
        else:
            log("Encoding:", f.get("name"))
            src = os.path.join(tmp, fid)
            try:
                download(fid, src)
                entry.update(encode(src, fid))
                encoded += 1
            except Exception as e:  # keep going: one bad file must not block the rest
                failed += 1
                log("  ! skipped:", e)
                if prev and have:
                    entry.update({k: prev[k] for k in ("w", "h", "dur")})
                    sig = prev.get("sig", "")
                else:
                    continue
            finally:
                if os.path.exists(src):
                    os.remove(src)
        entry["sig"] = sig
        entry.update(video=f"media/{fid}.mp4", preview=f"media/{fid}-p.mp4", poster=f"media/{fid}.jpg")
        out.append(entry)

    keep = {e["id"] for e in out}
    removed = 0
    for name in os.listdir(MEDIA):
        fid = re.sub(r"(-p)?\.(mp4|jpg)$", "", name)
        if fid not in keep and name != ".gitkeep":
            os.remove(os.path.join(MEDIA, name))
            removed += 1

    out.sort(key=lambda e: e.get("created", ""), reverse=True)
    if out != old_files:
        with open(MANIFEST, "w", encoding="utf-8") as f:
            json.dump({"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                       "files": out}, f, ensure_ascii=False, indent=1)
    log(f"Done: {encoded} encoded, {failed} skipped, {removed} old files removed, {len(out)} on the site.")
    if failed and not out:
        sys.exit(1)


if __name__ == "__main__":
    main()
