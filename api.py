import hmac
import json
import os
import time
from collections import deque
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

import whatsapp as wa
from engine import chat
from speech import transcribe

load_dotenv()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    allow_methods=["POST"],
    allow_headers=["X-Simulator"],
)
calls = deque()


@app.get("/webhook", response_class=PlainTextResponse)
def verify(request: Request):
    q = request.query_params
    secret = os.getenv("WA_VERIFY")
    if (
        not secret
        or q.get("hub.mode") != "subscribe"
        or not hmac.compare_digest(secret, q.get("hub.verify_token", ""))
    ):
        raise HTTPException(403)
    return q.get("hub.challenge", "")


@app.post("/webhook")
async def webhook(request: Request):
    raw = await request.body()
    if len(raw) > 1_000_000:
        raise HTTPException(413)
    if not os.getenv("WA_SECRET") or not hmac.compare_digest(
        wa.signature(raw), request.headers.get("x-hub-signature-256", "")
    ):
        raise HTTPException(403)
    try:
        wa.enqueue(json.loads(raw))
    except (ValueError, KeyError, TypeError):
        raise HTTPException(400)
    return {"ok": True}


@app.post("/simulate")
def simulate(
    request: Request,
    session: str = Form(pattern="^[a-zA-Z0-9-]{8,64}$"),
    mid: str = Form(pattern="^[a-zA-Z0-9-]{1,80}$"),
    text: str = Form("", max_length=500),
    region: Literal["NP", "IN"] = Form("NP"),
    audio: UploadFile | None = None,
    language: Literal["en", "hi", "ne", "auto"] = Form("auto"),
    fail: bool = Form(False),
    token: str | None = Form(None),
):
    if os.getenv("SIMULATOR") != "1" or request.headers.get("x-simulator") != "local":
        raise HTTPException(404)
    now = time.monotonic()
    while calls and calls[0] < now - 60:
        calls.popleft()
    if len(calls) >= 60:
        raise HTTPException(429)
    calls.append(now)
    if audio:
        data = audio.file.read(wa.MAX + 1)
        if len(data) > wa.MAX:
            raise HTTPException(413)
        try:
            text = transcribe(data, None if language == "auto" else language)
        except Exception:
            raise HTTPException(
                422, "Cannot transcribe. Check model and audio (60 seconds max)."
            )
    if not text.strip():
        raise HTTPException(422)
    return chat("sim:" + session, mid, text, region, fail, token, bool(audio))
