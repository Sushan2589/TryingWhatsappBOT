import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from intent import parse
from providers import REGIONS, SERVICES

COPY = {
    "help": (
        "Try ‘taxi to airport’ or ‘two chicken momos’.",
        "‘अस्पताल जान ट्याक्सी’ वा ‘दुई प्लेट चिकेन म:म’ लेख्नुहोस्।",
        "‘टैक्सी’ या ‘दो प्लेट बिरयानी’ लिखें।",
    ),
    "pickup": ("Where should we pick you up?", "कहाँबाट लिन आउने?", "कहाँ से लेना है?"),
    "destination": ("Where are you going?", "कहाँ जाने?", "कहाँ जाना है?"),
    "item": (
        "Which dish? Chicken momo, veg momo, biryani, dal bhat",
        "कुन खाना? चिकेन म:म, भेज म:म, बिरयानी, दाल भात",
        "क्या चाहिए? चिकन मोमो, वेज मोमो, बिरयानी, दाल भात",
    ),
    "quantity": ("How many plates (1–50)?", "कति प्लेट (१–५०)?", "कितनी प्लेट (१–५०)?"),
    "address": ("Where should we deliver?", "कहाँ पठाउने?", "कहाँ पहुँचाएँ?"),
    "quote": (
        "Confirm within 5 minutes? Reply yes or cancel.",
        "५ मिनेटभित्र हुन्छ वा रद्द भन्नुहोस्।",
        "५ मिनट में हाँ या रद्द लिखें।",
    ),
    "expired": (
        "Quote expired. Please start again.",
        "समय सकियो। फेरि सुरु गर्नुहोस्।",
        "समय खत्म। फिर से शुरू करें।",
    ),
    "accepted": ("Simulation accepted", "नमुना स्वीकार भयो", "डेमो स्वीकार हुआ"),
    "on_route": ("On the way", "बाटोमा छ", "रास्ते में है"),
    "completed": ("Completed", "पूरा भयो", "पूरा हुआ"),
    "cancelled": ("Cancelled", "रद्द भयो", "रद्द हुआ"),
    "failed": (
        "Provider failed. Nothing booked.",
        "सेवा असफल। बुक भएन।",
        "सेवा विफल। बुक नहीं हुआ।",
    ),
    "limit": (
        "Over limit. Nothing booked.",
        "सीमा नाघ्यो। बुक भएन।",
        "सीमा से अधिक। बुक नहीं हुआ।",
    ),
    "idle": ("No pending request.", "अनुरोध छैन।", "कोई अनुरोध नहीं।"),
    "busy": (
        "Check status or cancel first.",
        "पहिले स्थिति हेर्नुहोस् वा रद्द गर्नुहोस्।",
        "पहले स्थिति देखें या रद्द करें।",
    ),
    "review": (
        "Use the current quote to confirm.",
        "हालको प्रस्ताव पुष्टि गर्नुहोस्।",
        "मौजूदा प्रस्ताव की पुष्टि करें।",
    ),
}


def connect():
    db = sqlite3.connect(os.getenv("DB", "sahara.db"), timeout=45, isolation_level=None)
    db.executescript(
        Path(__file__).with_name("schema.sql").read_text(encoding="utf-8-sig")
    )
    return db


def advance(d, text, region, now, fail, token, voice):
    state = d.get("state", "idle")
    i = parse(text, d.get("language"), d.get("slot"))
    a = i.action
    lang = i.language
    d["language"] = lang

    def say(k):
        return COPY[k][["en", "ne", "hi"].index(lang)]

    if state in ("accepted", "on_route"):
        state = d["state"] = SERVICES[d["action"]].status(now - d["start"], d["eta"])
    if state == "quote" and now >= d["expires"]:
        d["state"] = "expired"
        return say("expired")
    if token is not None and token != d.get("id"):
        return say("review") + " " + d.get("summary", "")
    if a == "CHECK_STATUS":
        return (
            say(d.get("slot") or state)
            + " "
            + d.get("reference", "")
            + " "
            + d.get("summary", "")
        )
    if a in ("CANCEL_REQUEST", "REJECT_REQUEST"):
        if state in ("accepted", "on_route", "draft", "quote"):
            d["state"] = SERVICES[d["action"]].cancel()
            d.pop("slot", None)
            return say("cancelled")
        return say("idle")
    if a == "CONFIRM_REQUEST":
        if state != "quote":
            return say("idle") if state != "draft" else say(d["slot"])
        if voice:
            return say("review") + " " + d["summary"]
        if d["total"] > int(os.getenv("MAX_TOTAL", "3000")):
            d["state"] = "limit"
            return say("limit")
        d.update(SERVICES[d["action"]].create(d["id"], fail), start=now)
        return say(d["state"]) + " " + d.get("reference", "") + " " + d["summary"]
    if state == "quote":
        d["state"] = "cancelled"
        return say("cancelled") + " · " + say("help")
    if state in ("accepted", "on_route"):
        return say("busy") + " " + d["summary"]
    if a == "REQUEST_HELP":
        return say("help")
    if state != "draft":
        if a not in SERVICES:
            return say("help")
        d.clear()
        d.update(
            action=a,
            language=lang,
            state="draft",
            region=region,
            id=secrets.token_hex(8),
        )
        for k in ("item", "quantity", "pickup", "destination", "address"):
            if getattr(i, k):
                d[k] = getattr(i, k)
    else:
        k = d["slot"]
        if a in SERVICES and a != d["action"]:
            return say("busy")
        value = getattr(i, k)
        if k in ("pickup", "destination", "address") and a == "UNKNOWN":
            value = text.strip()
        if not value:
            return say(k)
        d[k] = value
        if k == "item" and i.quantity:
            d["quantity"] = i.quantity
    fields = (
        ("pickup", "destination")
        if d["action"] == "BOOK_RIDE"
        else ("item", "quantity", "address")
    )
    for k in fields:
        if not d.get(k):
            d["slot"] = k
            return say(k)
    d.pop("slot", None)
    r = REGIONS[d["region"]]
    d.update(
        SERVICES[d["action"]].quote(d, r),
        state="quote",
        currency=r.currency,
        expires=now + 300,
    )
    d["summary"] = (
        f"{d['provider']} · {d['detail']} · {r.currency} {d['total']} · ~{d['eta']} min"
    )
    return d["summary"] + "\n" + say("quote")


def chat(owner, mid, text, region="NP", fail=False, token=None, voice=False):
    with closing(connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT result FROM events WHERE owner=? AND mid=?", (owner, mid)
        ).fetchone()
        if row:
            return dict(json.loads(row[0]), duplicate=True)
        row = db.execute("SELECT body FROM sessions WHERE owner=?", (owner,)).fetchone()
        d = json.loads(row[0]) if row else {}
        now = int(time.time())
        reply = advance(d, text, region, now, fail, token, voice)
        body = json.dumps(d)
        result = dict(
            reply="SIMULATION · " + reply.strip(),
            request=d,
            transcript=text if voice else None,
        )
        db.execute("INSERT OR REPLACE INTO sessions VALUES (?,?)", (owner, body))
        if d.get("reference"):
            db.execute(
                "INSERT OR REPLACE INTO bookings VALUES (?,?,?,?)",
                (d["id"], owner, body, d["start"]),
            )
        db.execute(
            "INSERT INTO events VALUES (?,?,?,?)", (owner, mid, json.dumps(result), now)
        )
        db.commit()
        return result
