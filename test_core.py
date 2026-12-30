import pytest

import engine
from engine import chat


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("DB", str(tmp_path / "test.db"))
    monkeypatch.delenv("INTENT_MODEL", raising=False)


@pytest.mark.parametrize(
    "text,lang,slot",
    [
        ("मलाई अस्पताल जान ट्याक्सी बोलाइदेऊ।", "ne", "pickup"),
        ("दुई प्लेट चिकेन म:म मगाइदेऊ।", "ne", "address"),
        ("मुझे दो प्लेट बिरयानी मंगवा दो।", "hi", "address"),
        ("Book me a ride to the airport.", "en", "pickup"),
    ],
)
def test_multilingual(text, lang, slot):
    d = chat("p", "1", text)["request"]
    assert (d["language"], d["slot"]) == (lang, slot)
    q = chat("p", "2", "Thamel")["request"]
    assert q["state"] == "quote"
    assert chat("other", "1", "yes")["request"].get("reference") is None
    assert chat("p", "3", "yes", token="old")["request"]["state"] == "quote"
    assert chat("p", "4", "हुन्छ")["request"]["reference"].startswith("SIM-")
    assert chat("p", "4", "हुन्छ")["duplicate"]
    chat("p", "5", "yes")
    assert engine.connect().execute("select count(*) from bookings").fetchone() == (1,)
    assert chat("p", "6", "cancel")["request"]["state"] == "cancelled"


@pytest.mark.parametrize("case", ["expired", "limit", "failed"])
def test_block(case, monkeypatch):
    q = chat("p", "1", "taxi from Home to Airport", "IN")["request"]
    assert q["currency"] == "INR"
    if case == "expired":
        monkeypatch.setattr(engine.time, "time", lambda: q["expires"])
    if case == "limit":
        monkeypatch.setenv("MAX_TOTAL", "10")
    assert chat("p", "2", "yes", fail=case == "failed")["request"]["state"] == case
