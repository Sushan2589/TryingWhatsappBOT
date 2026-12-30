"use client";
import { useState, useRef, useEffect } from "react";
type State = {
  state?: string;
  id?: string;
  slot?: string;
  action?: string;
  expires?: number;
  reference?: string;
  summary?: string;
  language?: string;
};
const prompts = [
  "मलाई अस्पताल जान ट्याक्सी बोलाइदेऊ।",
  "दुई प्लेट चिकेन म:म मगाइदेऊ।",
  "मुझे दो प्लेट बिरयानी मंगवा दो।",
  "Book me a ride to the airport.",
];
export default function Home() {
  const [lines, setLines] = useState<string[]>([]),
    [text, setText] = useState(""),
    [busy, setBusy] = useState(false),
    [fail, setFail] = useState(false),
    [region, setRegion] = useState("NP"),
    [language, setLanguage] = useState("auto"),
    [d, setD] = useState<State>({});
  const session = useRef(""),
    log = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [lines, busy]);
  function reset() {
    session.current = "";
    setLines([]);
    setText("");
    setD({});
    setFail(false);
  }
  async function send(message: string, file?: File, token?: string) {
    if (busy || (!message.trim() && !file)) return;
    setBusy(true);
    setText("");
    session.current ||= crypto.randomUUID();
    const body = new FormData();
    for (const [k, v] of Object.entries({
      session: session.current,
      mid: crypto.randomUUID(),
      region,
      text: message,
      language,
      fail: String(fail),
    }))
      body.set(k, v);
    if (file) body.set("audio", file);
    if (token) body.set("token", token);
    let shown = file ? "Voice note" : message;
    try {
      const res = await fetch("http://127.0.0.1:8000/simulate", {
        method: "POST",
        headers: { "X-Simulator": "local" },
        body,
      });
      if (!res.ok)
        throw Error(
          res.status === 422
            ? "Check audio format, speech model or input length."
            : "Simulator error " + res.status,
        );
      const r = await res.json();
      setLines((old) => [
        ...old,
        r.transcript ? "Voice · " + r.transcript : shown,
        r.reply,
      ]);
      setD(r.request);
    } catch (e) {
      setLines((old) => [
        ...old,
        shown,
        String(e) +
          " · Check FastAPI on port 8000. Send status before retrying.",
      ]);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="max-w-5xl mx-auto px-5 py-7">
      <header className="flex items-center justify-between border-b border-[#ccd7cd] pb-5">
        <h1 className="text-4xl tracking-tight">
          Sahara<span className="text-orange-600">.</span>
        </h1>
        <small className="text-amber-900 bg-[#ffebcb] px-3 py-2 rounded-full">
          Local simulation
        </small>
      </header>
      <div className="grid md:grid-cols-[1fr_290px] gap-7 mt-8">
        <section className="rounded-2xl border border-[#d5ded5] bg-white overflow-hidden">
          <div className="flex items-center justify-between p-5">
            <div>
              <h2 className="text-2xl">Family assistant</h2>
              <p className="text-sm text-slate-600">
                No real bookings or charges
              </p>
            </div>
            <button disabled={busy} onClick={reset}>
              New chat
            </button>
          </div>
          <div
            ref={log}
            aria-live="polite"
            className="h-[48vh] min-h-72 overflow-y-auto bg-[#edf2eb] p-5 space-y-3"
          >
            {!lines.length && (
              <>
                <h2 className="text-3xl mt-3">How can I help today?</h2>
                <p className="mb-6">Try a request or upload a voice note.</p>
                {prompts.map((p) => (
                  <button
                    className="block text-left"
                    disabled={busy}
                    key={p}
                    onClick={() => send(p)}
                  >
                    {p}
                  </button>
                ))}
              </>
            )}
            {lines.map((l, i) => (
              <p
                key={i}
                className={
                  "rounded-xl w-fit max-w-[88%] py-3 px-4 " +
                  (i % 2 ? "bg-white" : "ml-auto bg-[#18584a] text-white")
                }
              >
                {l}
              </p>
            ))}
            {busy && <p>Processing…</p>}
            {d.state === "quote" && !busy && (
              <div className="flex gap-2">
                <button
                  className="primary"
                  onClick={() => send("yes", undefined, d.id)}
                >
                  Confirm simulation
                </button>
                <button onClick={() => send("cancel", undefined, d.id)}>
                  Cancel
                </button>
              </div>
            )}
          </div>
          <form
            className="flex gap-2 p-4"
            onSubmit={(e) => {
              e.preventDefault();
              send(text);
            }}
          >
            <input
              aria-label="Message"
              className="min-w-0 flex-1 px-2"
              placeholder="Type a message…"
              maxLength={500}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <button disabled={busy} className="primary">
              Send →
            </button>
          </form>
          <div className="px-4 pb-4 flex gap-2 flex-wrap">
            <label className="upload focus-within:ring">
              Upload audio
              <input
                type="file"
                disabled={busy}
                className="sr-only"
                accept="audio/*"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) send("", f);
                  e.target.value = "";
                }}
              />
            </label>
            <button
              disabled={busy}
              onClick={() =>
                send(region === "NP" ? "27.7172, 85.3240" : "28.6139, 77.2090")
              }
            >
              Share test location
            </button>
            <button disabled={busy} onClick={() => send("status")}>
              Status
            </button>
          </div>
        </section>
        <aside className="py-3 space-y-5">
          <small>Test settings</small>
          <label className="block">
            Region
            <select
              className="block w-full mt-2"
              disabled={busy || !!lines.length}
              value={region}
              onChange={(e) => setRegion(e.target.value)}
            >
              <option value="NP">Nepal · NPR</option>
              <option value="IN">India · INR</option>
            </select>
          </label>
          <label className="block">
            Voice language
            <select
              className="block w-full mt-2"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
            >
              <option value="auto">Auto detect</option>
              <option value="ne">नेपाली</option>
              <option value="hi">हिन्दी</option>
              <option value="en">English</option>
            </select>
          </label>
          <label className="flex gap-2">
            <input
              type="checkbox"
              checked={fail}
              onChange={(e) => setFail(e.target.checked)}
            />
            Force provider failure
          </label>
          <hr className="border-[#ccd7cd]" />
          <small>Current request</small>
          <h2 className="text-3xl capitalize">
            {d.state?.replaceAll("_", " ") || "Ready"}
          </h2>
          <p>
            {d.action?.replaceAll("_", " ")} {d.language}
          </p>
          {d.slot && <p>Waiting for {d.slot}</p>}
          <p>{d.summary}</p>
          {d.state === "quote" && d.expires && (
            <p>Expires at {new Date(d.expires * 1000).toLocaleTimeString()}</p>
          )}
          <p>{d.reference}</p>
          <p className="text-sm text-slate-600">
            Use fictional details. Audio up to 60 seconds and 8 MB. Type cancel
            to stop a request.
          </p>
        </aside>
      </div>
    </main>
  );
}
