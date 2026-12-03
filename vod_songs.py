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
    redirect URI http://127.0.0.1:8888/callback, then set:
        SPOTIPY_CLIENT_ID=...
        SPOTIPY_CLIENT_SECRET=...
        SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback
"""
