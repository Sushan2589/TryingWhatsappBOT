import hashlib
import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

import api
import whatsapp as wa
from engine import connect


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    for k, v in dict(
        DB=str(tmp_path / "x.db"),
        SIMULATOR="1",
        WA_SECRET="fixture",
        WA_VERIFY="challenge",
        WA_TESTERS="123",
        WA_VERSION="vTest",
        WA_PHONE_ID="456",
    ).items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("INTENT_MODEL", raising=False)


def test_webhook(monkeypatch):
    c = TestClient(api.app)
    assert (
        c.get(
            "/webhook?hub.mode=subscribe&hub.verify_token=challenge&hub.challenge=42"
        ).text
        == "42"
    )
    assert c.post("/webhook", content=b"{}").status_code == 403
    monkeypatch.setattr(wa, "transcribe", lambda data, lang: "taxi to Airport")
    sent = []

    def transport(req):
        if req.method == "POST":
            sent.append(json.loads(req.content))
            return httpx.Response(200, json={})
        if req.url.host == "lookaside.fbsbx.com":
            return httpx.Response(200, content=b"sample")
        return httpx.Response(
            200,
            json={
                "url": "https://lookaside.fbsbx.com/test",
                "sha256": hashlib.sha256(b"sample").hexdigest(),
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(transport))
    for n, (kind, obj) in enumerate(
        [
            ("audio", {"id": "1"}),
            ("location", {"latitude": 27.7, "longitude": 85.3}),
            ("text", {"body": "yes"}),
        ]
    ):
        m = {
            "type": kind,
            kind: obj,
            "from": "123",
            "id": str(n),
            "timestamp": int(time.time()),
        }
        value = {"metadata": {"phone_number_id": "456"}, "messages": [m]}
        raw = json.dumps({"entry": [{"changes": [{"value": value}]}]}).encode()
        for _ in range(2):
            assert c.post(
                "/webhook",
                content=raw,
                headers={"X-Hub-Signature-256": wa.signature(raw)},
            ).is_success
        assert wa.tick(client)
        assert not wa.tick(client)
    assert sent[1]["type"] == "interactive"
    assert "SIM-" in sent[2]["text"]["body"]
    assert connect().execute("select count(*) from bookings").fetchone() == (1,)


def test_upload(monkeypatch):
    monkeypatch.setattr(api, "transcribe", lambda data, lang: "two chicken momos")
    c = TestClient(api.app)
    data = {"session": "fixture123", "mid": "one"}
    assert c.post("/simulate", data=data).status_code == 404
    r = c.post(
        "/simulate",
        data=data,
        headers={"X-Simulator": "local"},
        files={"audio": ("a.ogg", b"audio")},
    )
    assert r.json()["request"]["slot"] == "address"


def test_isolated_webhook(monkeypatch):
    from wa_local import endpoint

    c = TestClient(endpoint())
    assert c.post("/simulate").status_code == 404
    assert (
        c.get(
            "/webhook?hub.mode=subscribe&hub.verify_token=challenge&hub.challenge=17"
        ).text
        == "17"
    )
    assert c.post("/webhook", content=b"{}").status_code == 403


def test_nepali_audio(monkeypatch):
    import base64

    monkeypatch.setenv("WA_LANGUAGE", "ne")

    def decode(data, lang):
        assert lang == "ne" and data == b"ogg"
        return "दुई प्लेट चिकेन म:म मगाइदेऊ।"

    monkeypatch.setattr(wa, "transcribe", decode)

    def transport(req):
        if req.url.host == "lookaside.fbsbx.com":
            return httpx.Response(200, content=b"ogg")
        return httpx.Response(
            200,
            json={
                "url": "https://lookaside.fbsbx.com/file",
                "sha256": base64.b64encode(hashlib.sha256(b"ogg").digest()).decode(),
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(transport))
    result = wa.process(
        client, {"from": "123", "id": "voice", "type": "audio", "audio": {"id": "42"}}
    )
    assert "कहाँ पठाउने" in result["text"]["body"]
