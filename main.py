import os, shutil, tempfile, glob
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
import yt_dlp
from yt_dlp.utils import download_range_func

MAX_CLIP_SECONDS = 600  # 10 min limit per clip
app = FastAPI(title="ClipGrab")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Content-Disposition"])

@app.get("/api/info")
def info(url: str):
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "noplaylist": True}) as y:
            d = y.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(400, f"Video info nahi mili: {str(e)[:200]}")
    return {"title": d.get("title"), "duration": d.get("duration"), "thumbnail": d.get("thumbnail")}

@app.get("/api/clip")
def clip(url: str, start: float, end: float):
    if end <= start:
        raise HTTPException(400, "End time start se bara hona chahiye.")
    if end - start > MAX_CLIP_SECONDS:
        raise HTTPException(400, f"Clip {MAX_CLIP_SECONDS // 60} minute se chhota rakhein.")
    tmp = tempfile.mkdtemp()
    opts = {
        "quiet": True, "noplaylist": True,
        "format": "bv*[height<=1080]+ba/b[height<=1080]/b",
        "merge_output_format": "mp4",
        "download_ranges": download_range_func(None, [(start, end)]),
        "force_keyframes_at_cuts": True,
        "outtmpl": os.path.join(tmp, "clip.%(ext)s"),
    }
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([url])
        files = glob.glob(os.path.join(tmp, "clip.*"))
        if not files:
            raise RuntimeError("Clip ban nahi saka.")
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        raise HTTPException(400, f"Download fail: {str(e)[:200]}")
    return FileResponse(files[0], media_type="video/mp4", filename="clip.mp4",
                        background=BackgroundTask(shutil.rmtree, tmp, True))

@app.get("/")
def home():
    return FileResponse(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"))
