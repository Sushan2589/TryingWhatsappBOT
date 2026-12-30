import base64
import hashlib
import hmac
import json
import os
import time
from contextlib import closing
from urllib.parse import urlsplit

import httpx

from engine import chat, connect
from speech import transcribe

MAX = 8_000_000


def signature(raw):
    return (
        "sha256="
        + hmac.new(os.environ["WA_SECRET"].encode(), raw, hashlib.sha256).hexdigest()
    )


def enqueue(payload):
    with closing(connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                v = change["value"]
                if (
                    v.get("metadata", {}).get("phone_number_id")
                    != os.environ["WA_PHONE_ID"]
                ):
                    continue
                for s in v.get("statuses", []):
                    db.execute(
                        "INSERT OR REPLACE INTO deliveries VALUES(?,?,?)",
                        (s["id"], s["status"], int(s["timestamp"])),
                    )
                for m in v.get("messages", []):
                    if m["from"] not in os.environ["WA_TESTERS"].split(","):
                        continue
                    db.execute(
                        "INSERT OR IGNORE INTO inbox(mid,payload) VALUES(?,?)",
                        (m["id"], json.dumps(m)),
                    )
        db.commit()


def graph():
    return "https://graph.facebook.com/" + os.environ["WA_VERSION"] + "/"


def audio(client, media):
    if not media["id"].isdigit():
        raise ValueError()
    meta = (
        client.get(
            graph() + media["id"], params={"phone_number_id": os.environ["WA_PHONE_ID"]}
        )
        .raise_for_status()
        .json()
    )
    u = urlsplit(meta["url"])
    if u.scheme != "https" or u.netloc != "lookaside.fbsbx.com":
        raise ValueError()
    buf = bytearray()
    with client.stream("GET", meta["url"]) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(65536):
            buf.extend(chunk)
            if len(buf) > MAX:
                raise ValueError()
    digest = hashlib.sha256(buf)
    if meta["sha256"] not in (
        digest.hexdigest(),
        base64.b64encode(digest.digest()).decode("ascii"),
    ):
        raise ValueError()
    return transcribe(bytes(buf), os.getenv("WA_LANGUAGE") or None)


def process(client, m):
    kind = m["type"]
    token = None
    if kind == "text":
        text = m["text"]["body"]
    elif kind == "location":
        l = m["location"]
        text = f"{float(l['latitude']):.5f}, {float(l['longitude']):.5f}"
    elif kind == "interactive":
        button = m["interactive"]["button_reply"]["id"]
        text, _, token = button.partition(":")
        if text not in ("yes", "cancel") or not token:
            raise ValueError()
    elif kind == "audio":
        text = audio(client, m["audio"])
    else:
        raise ValueError()
    if not 0 < len(text.strip()) <= 500:
        raise ValueError()
    owner = "wa:" + hashlib.sha256(m["from"].encode()).hexdigest()
    r = chat(
        owner,
        m["id"],
        text,
        os.getenv("REGION", "NP"),
        token=token,
        voice=kind == "audio",
    )
    d = r["request"]
    if d.get("state") == "quote":
        buttons = [
            {"type": "reply", "reply": {"id": cmd + ":" + d["id"], "title": title}}
            for cmd, title in [
                ("yes", {"ne": "हुन्छ", "hi": "हाँ", "en": "Confirm"}[d["language"]]),
                ("cancel", "Cancel"),
            ]
        ]
        return {
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": r["reply"]},
                "action": {"buttons": buttons},
            },
        }
    return {"type": "text", "text": {"body": r["reply"]}}


def tick(client):
    # Run one worker. Retry persisted replies without re-running fulfillment.
    with closing(connect()) as db:
        row = db.execute(
            "SELECT mid,payload,reply,attempts FROM inbox WHERE attempts<4 ORDER BY rowid LIMIT 1"
        ).fetchone()
        if not row:
            return False
        mid, payload, reply, n = row
        m = json.loads(payload)
        try:
            if 0 <= time.time() - int(m["timestamp"]) < 86300:
                if not reply:
                    try:
                        body = process(client, m)
                    except ValueError:
                        body = {
                            "type": "text",
                            "text": {
                                "body": "SIMULATION · Please send text or a short voice note."
                            },
                        }
                    reply = json.dumps(body)
                    db.execute("UPDATE inbox SET reply=? WHERE mid=?", (reply, mid))
                client.post(
                    graph() + os.environ["WA_PHONE_ID"] + "/messages",
                    json={
                        "messaging_product": "whatsapp",
                        "to": m["from"],
                        **json.loads(reply),
                    },
                ).raise_for_status()
            db.execute(
                "UPDATE inbox SET attempts=5,payload='',reply=NULL WHERE mid=?", (mid,)
            )
        except Exception as exc:
            print(
                json.dumps(
                    {
                        "event": "worker_failure",
                        "type": type(exc).__name__,
                        "attempt": n + 1,
                    }
                ),
                flush=True,
            )
            db.execute("UPDATE inbox SET attempts=attempts+1 WHERE mid=?", (mid,))
            time.sleep(2**n)
        return True


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    with httpx.Client(
        headers={"Authorization": "Bearer " + os.environ["WA_TOKEN"]},
        timeout=20,
        follow_redirects=False,
    ) as client:
        while True:
            if not tick(client):
                time.sleep(1)
