#!/usr/bin/env python3
"""
vod_songs.py - pull the song names shown in a stream VOD's "now playing"
overlay and (optionally) put them into a Spotify playlist.

Setup (once):
    pip install yt-dlp opencv-python pytesseract rapidfuzz spotipy
    # plus the system tools:
    #   macOS:   brew install ffmpeg tesseract
    #   Windows: install ffmpeg + Tesseract-OCR and add both to PATH
    #   Linux:   sudo apt install ffmpeg tesseract-ocr

Usage:
    # 1. Check the crop box lands on the song overlay (saves crop_preview.png)
    python vod_songs.py URL --preview --at 1800

    # 2. Extract songs to songs.txt
    python vod_songs.py URL

    # 3. Same, and build a Spotify playlist
    python vod_songs.py URL --spotify --playlist "Liam stream songs"

Spotify setup for --spotify:
    Create an app at https://developer.spotify.com/dashboard, add the
    redirect URI http://127.0.0.1:8888/callback, then fill in .env next to
    this script (real environment variables win over it):
        SPOTIPY_CLIENT_ID=...
        SPOTIPY_CLIENT_SECRET=...
        SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback
"""
import argparse
import os
import re
import sys

import cv2
import pytesseract
from rapidfuzz import fuzz

# Windows Tesseract installer doesn't add itself to PATH
_WIN_TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.name == "nt" and os.path.exists(_WIN_TESS):
    pytesseract.pytesseract.tesseract_cmd = _WIN_TESS

# Crop box as fractions of the frame: (left, top, right, bottom).
# Default = the bottom-right "now playing" text (artist + title), right of
# the album art and below chat. Tune with --preview, then --box.
DEFAULT_BOX = (0.868, 0.94, 1.00, 1.00)


def load_env(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")):
    # shortcut: plain KEY=value lines only, use python-dotenv if quoting is needed
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                key, sep, val = line.strip().partition("=")
                if sep and not key.startswith("#"):
                    os.environ.setdefault(key.strip(), val.strip())


def download(url, out="vod.mp4"):
    if os.path.exists(out):
        print(f"Using existing {out}")
        return out
    import yt_dlp
    opts = {
        # 720p is plenty for reading text and keeps the file manageable
        "format": "bv*[height<=720][ext=mp4]/bv*[height<=720]/best[height<=720]",
        "outtmpl": out,
        "quiet": False,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    return out


def crop(frame, box):
    h, w = frame.shape[:2]
    l, t, r, b = box
    return frame[int(t * h):int(b * h), int(l * w):int(r * w)]


def ocr(img):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
    # Try normal and inverted (overlays are often light text on dark)
    best = ""
    for g in (gray, 255 - gray):
        _, th = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        text = pytesseract.image_to_string(th, config="--psm 6")
        text = clean(text)
        if len(text) > len(best):
            best = text
    return best


def clean(text):
    lines = [re.sub(r"[^\w\s&'().,!?/:-]|_", "", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if len(ln) >= 2]
    text = " - ".join(lines)
    text = re.sub(r"(?i)\b(now playing|playing|song|music)\b:?", "", text)
    return re.sub(r"\s+", " ", text).strip(" -")


def extract(video, box, every):
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    songs, t = [], 0.0
    while t < total:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        if not ok:
            break
        text = ocr(crop(frame, box))
        if len(text) >= 4 and not any(fuzz.token_set_ratio(text, s) >= 85 for _, s in songs):
            stamp = f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{int(t % 60):02d}"
            songs.append((stamp, text))
            print(f"[{stamp}] {text}")
        t += every
        if int(t) % 1800 < every:
            print(f"... {t / total:.0%} scanned")
    cap.release()
    return songs


def preview(video, box, at):
    cap = cv2.VideoCapture(video)
    cap.set(cv2.CAP_PROP_POS_MSEC, at * 1000)
    ok, frame = cap.read()
    if not ok:
        sys.exit("Couldn't read that timestamp.")
    h, w = frame.shape[:2]
    l, t, r, b = box
    marked = frame.copy()
    cv2.rectangle(marked, (int(l * w), int(t * h)), (int(r * w), int(b * h)), (0, 0, 255), 3)
    cv2.imwrite("frame_preview.png", marked)
    cv2.imwrite("crop_preview.png", crop(frame, box))
    print("Saved frame_preview.png (red box) and crop_preview.png")
    print("OCR reads:", repr(ocr(crop(frame, box))))


def to_spotify(songs, name):
    import spotipy
    from spotipy.oauth2 import SpotifyOAuth
    sp = spotipy.Spotify(auth_manager=SpotifyOAuth(scope="playlist-modify-private"))
    # users/{id}/playlists is 403 for dev-mode apps; me/playlists works
    pl = sp.current_user_playlist_create(name, public=False,
                                         description="Songs pulled from a stream VOD")
    uris, missed = [], []
    for _, text in songs:
        res = sp.search(q=text.replace(" - ", " "), type="track", limit=1)
        items = res["tracks"]["items"]
        if items:
            tr = items[0]
            uris.append(tr["uri"])
            print(f"+ {tr['name']} - {tr['artists'][0]['name']}   (from: {text})")
        else:
            missed.append(text)
    uris = list(dict.fromkeys(uris))
    for i in range(0, len(uris), 100):
        sp.playlist_add_items(pl["id"], uris[i:i + 100])
    print(f"\nAdded {len(uris)} tracks to '{name}': {pl['external_urls']['spotify']}")
    if missed:
        print("Not found (add by hand):")
        for m in missed:
            print("  -", m)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("url", help="YouTube URL, or a local video file")
    p.add_argument("--every", type=float, default=10, help="seconds between samples")
    p.add_argument("--box", type=float, nargs=4, default=DEFAULT_BOX,
                   metavar=("L", "T", "R", "B"), help="crop box as frame fractions")
    p.add_argument("--preview", action="store_true", help="test the crop box and exit")
    p.add_argument("--at", type=float, default=600, help="timestamp (s) for --preview")
    p.add_argument("--spotify", action="store_true", help="create a Spotify playlist")
    p.add_argument("--playlist", default="Stream songs")
    a = p.parse_args()
    load_env()
    # fail before the long scan, not after it
    if a.spotify and not all(os.environ.get(k) for k in
                             ("SPOTIPY_CLIENT_ID", "SPOTIPY_CLIENT_SECRET", "SPOTIPY_REDIRECT_URI")):
        p.error("--spotify needs SPOTIPY_CLIENT_ID, SPOTIPY_CLIENT_SECRET and SPOTIPY_REDIRECT_URI set")

    video = a.url if os.path.exists(a.url) else download(a.url)
    if a.preview:
        return preview(video, a.box, a.at)

    songs = extract(video, a.box, a.every)
    with open("songs.txt", "w", encoding="utf-8") as f:
        for stamp, text in songs:
            f.write(f"{stamp}\t{text}\n")
    print(f"\n{len(songs)} unique songs saved to songs.txt")

    if a.spotify and songs:
        to_spotify(songs, a.playlist)


if __name__ == "__main__":
    main()