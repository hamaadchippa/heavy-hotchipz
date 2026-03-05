#!/usr/bin/env python3
"""
Noor — نور (Light)
A Quran companion web app. FastAPI + Jinja2 + streaming Claude reflections.

Run:  python3 main.py
Then: open http://localhost:8000
"""

import json
import os
import random
from pathlib import Path

import requests
import anthropic
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from dotenv import load_dotenv

# ── Environment ──────────────────────────────────────────────────────────────

DDI_ENV = Path(__file__).parent.parent / "daily-dose-of-islam" / ".env"
load_dotenv(DDI_ENV if DDI_ENV.exists() else Path(__file__).parent / ".env")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# ── App setup ─────────────────────────────────────────────────────────────────

app       = FastAPI(title="Noor")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

AYAH_COUNTS = [
    7,   286, 200, 176, 120, 165, 206, 75,  129, 109,
    123, 111, 43,  52,  99,  128, 111, 110, 98,  135,
    112, 78,  118, 64,  77,  227, 93,  88,  69,  60,
    34,  30,  73,  54,  45,  83,  182, 88,  75,  85,
    54,  53,  89,  59,  37,  35,  38,  29,  18,  45,
    60,  49,  62,  55,  78,  96,  29,  22,  24,  13,
    14,  11,  11,  18,  12,  12,  30,  52,  52,  44,
    28,  28,  20,  56,  40,  31,  50,  40,  46,  42,
    29,  19,  36,  25,  22,  17,  19,  26,  30,  20,
    15,  21,  11,  8,   8,   19,  5,   8,   8,   11,
    11,  8,   3,   9,   5,   4,   7,   3,   6,   3,
    5,   4,   5,   6,
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def fetch_json(url: str) -> dict:
    r = requests.get(url, timeout=12)
    r.raise_for_status()
    return r.json()


# ── Pages ─────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    data   = fetch_json("https://api.alquran.cloud/v1/surah")
    surahs = data["data"]
    return templates.TemplateResponse("home.html", {
        "request":     request,
        "surahs_json": json.dumps(surahs, ensure_ascii=False),
    })


@app.get("/random")
def random_verse():
    surah = random.randint(1, 114)
    ayah  = random.randint(1, AYAH_COUNTS[surah - 1])
    return RedirectResponse(f"/surah/{surah}/{ayah}")


@app.get("/surah/{num}", response_class=HTMLResponse)
def surah_page(request: Request, num: int):
    data  = fetch_json(f"https://api.alquran.cloud/v1/surah/{num}/en.sahih")
    surah = data["data"]
    return templates.TemplateResponse("surah.html", {
        "request": request,
        "surah":   surah,
    })


@app.get("/surah/{num}/{ayah}", response_class=HTMLResponse)
def verse_page(request: Request, num: int, ayah: int):
    ar = fetch_json(f"https://api.alquran.cloud/v1/ayah/{num}:{ayah}/quran-uthmani")["data"]
    en = fetch_json(f"https://api.alquran.cloud/v1/ayah/{num}:{ayah}/en.sahih")["data"]

    verse = {
        "verse_key":    f"{num}:{ayah}",
        "surah_num":    num,
        "ayah_num":     ayah,
        "surah_name":   ar["surah"]["englishName"],
        "surah_arabic": ar["surah"]["name"],
        "arabic_text":  ar["text"],
        "english_text": en["text"],
        "juz":          ar.get("juz", "?"),
        "page":         ar.get("page", "?"),
    }

    return templates.TemplateResponse("verse.html", {
        "request":    request,
        "verse":      verse,
        "verse_json": json.dumps(verse, ensure_ascii=False),
    })


@app.get("/manifest.json")
def manifest():
    return JSONResponse({
        "name":             "Noor — Quran Companion",
        "short_name":       "Noor",
        "start_url":        "/",
        "display":          "standalone",
        "background_color": "#F8F1E3",
        "theme_color":      "#7A9E6E",
        "icons":            [],
    })


# ── Streaming reflection API ──────────────────────────────────────────────────

class ReflectRequest(BaseModel):
    verse_key:    str
    surah_name:   str
    arabic_text:  str
    english_text: str


@app.post("/api/reflect")
def reflect(body: ReflectRequest):
    prompt = f"""You are a thoughtful Islamic scholar and spiritual guide.

Verse: Surah {body.surah_name} ({body.verse_key})
Arabic: {body.arabic_text}
English: {body.english_text}

Write a reflection in exactly this format, with no other text before or after:

CONTEXT: [1-2 sentences on where this verse sits in the Surah and any noteworthy context of revelation (Asbab al-Nuzul) if known.]

REFLECTION: [2-3 sentences of rich spiritual insight — what this verse reveals about Allah, the human condition, or the path of faith. Contemplative and timeless.]

INSIGHT: [One powerful, memorable sentence — a single lesson this verse offers for life today. Make it feel like something worth writing down.]"""

    ac = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    def generate():
        with ac.messages.stream(
            model="claude-sonnet-4-6",
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            for text in stream.text_stream:
                yield text

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
