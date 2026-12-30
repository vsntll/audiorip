# audiorip

Project page: [vsntll.github.io/p/audiorip](https://vsntll.github.io/p/audiorip/)

Reads the "now playing" overlay in a stream VOD with OCR, writes the songs to
`songs.txt`, and can build a private Spotify playlist from them.

## Setup

1. `pip install -r requirements.txt`
2. Install [Tesseract](https://github.com/tesseract-ocr/tesseract) and ffmpeg.
3. For Spotify, create an app at https://developer.spotify.com/dashboard with the
   redirect URI `http://127.0.0.1:8888/callback`, copy `.env.example` to `.env`,
   and fill in the ID and secret.

## Usage

```
python vod_songs.py URL --preview --at 1800   # check the crop box
python vod_songs.py URL                       # write songs.txt
python vod_songs.py URL --spotify --playlist "Stream songs"
```

If the red box in `frame_preview.png` misses the overlay, pass
`--box L T R B` as fractions of the frame.

## Limits

- An existing `vod.mp4` in the current folder is reused, whatever URL you pass.
- Songs are only found while the overlay is on screen.
- OCR garbles some titles, so check the playlist.
