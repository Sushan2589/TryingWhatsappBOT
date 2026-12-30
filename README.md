# Sahara
Everyday help, one voice note away.

A local, Nepal-first proof of concept for requesting a ride or a meal by text or voice. All fulfillment is simulated. No payment, dispatch, production customer data or provider credentials are needed.

## Run on Windows
Tested with Python 3.13, Node 22 and npm. From the project root in PowerShell:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
$env:SIMULATOR="1"
.venv/Scripts/python -m uvicorn api:app --no-access-log
```

In another terminal at the same root:

```powershell
cd web
npm.cmd ci
npm.cmd run build
npm.cmd start
```

Open http://127.0.0.1:3000. Keep both processes running. For frontend development use npm.cmd run dev instead of build/start. Alternative local setup with Docker Compose v2 is `docker compose up --build` (untested). Compose starts the simulator only, with a named database volume. The web client targets port 8000 on the browser machine.

## Five-minute walkthrough

1. Select Nepal and choose “दुई प्लेट चिकेन म:म मगाइदेऊ।” Share a test location. Two plates at 220 plus 65 delivery should total NPR 505.
2. Check the details and press Confirm simulation or type हुन्छ. A SIM reference only represents a local record. Type status and then cancel. Status is computed on demand and changes after one minute and again at the estimated completion time.
3. Start a new chat and choose India. Send “मुझे दो प्लेट बिरयानी मंगवा दो।” Supply a fictional address. Try ठीक है or select Force provider failure before confirming.
4. Upload a WAV, MP3, WebM or Ogg voice note saying “Book me a ride to the airport.” Give the pickup and check the quote. Speech is limited to 8 MB and 60 seconds. Select a language hint for short notes. Voice alone cannot approve a quote. Use a button or typed reply.
5. A quote expires in five minutes. A proposed change while reviewing cancels the old quote. Send the full replacement request. One request at a time per chat. New chat starts an independent session and does not erase data.

## Speech and intent
The first audio request downloads multilingual faster-whisper tiny from Hugging Face. CPU inference is local. Set WHISPER_MODEL to small or a compatible local model directory for other accuracy/resource tradeoffs. Nepali and Hindi speech quality needs evaluation with native speakers. Tiny can mistranscribe names and numbers. Always inspect quotes.

Copy .env.example to .env for optional configuration. Without INTENT_MODEL, deterministic multilingual rules handle the examples, explicit commands and slot filling. For structured model extraction set OPENAI_API_KEY and INTENT_MODEL to a model available to your account supporting [structured outputs](https://platform.openai.com/docs/guides/structured-outputs). This sends message content including transcripts and possible addresses to OpenAI with store disabled. Obtain permission first. Model errors fall back to rules. The model has no execution tools. Only exact command matches authorize transitions.

Menu seeds and Nepal/India prices live in providers.py. Only one dish per request. Unsupported dishes require a menu selection. Routes use fixed distance bands, no maps or verified availability. MAX_TOTAL is a per-request ceiling in whole local currency units. Buttons bind to a unique immutable quote. Bare yes refers to the sole pending quote. Text replies can be delayed or ambiguous, so require stronger binding for any future real payment.

## Meta test channel

Read [integration research and policy gates](DESIGN.md) first. No Meta account was exercised in development. Configure a test app, test phone and allowed recipient through Meta. In a separate private test environment set SIMULATOR=0. Fill in:

- WA_VERSION from the current Meta app dashboard including the v prefix, WA_PHONE_ID for the sender, WA_TOKEN for messaging and WA_SECRET for the Meta app secret.
- WA_VERIFY as your own unpredictable verification string. WA_TESTERS is a comma-separated allowlist of test sender WhatsApp IDs, digits only, no spaces. Set REGION to NP or IN and optionally WA_LANGUAGE to ne, hi or en.
- Run the API as above without overriding SIMULATOR. Run exactly one `.venv/Scripts/python whatsapp.py` worker from the same folder with the same database. Preload the model before inviting testers.
- Reverse proxy only GET and POST /webhook over HTTPS. Limit request bodies, rate-limit at ingress, redact query strings and disable request logging. Register the URL and verify token in Meta and subscribe the WABA to messages. Never tunnel the simulator.
- Send a text, then a voice note from the allowed device. Check replies, button behavior and deliveries in SQLite. Media downloads accept only HTTPS lookaside.fbsbx.com without redirects and check the returned SHA-256. Validate Meta media formats and host against the active version before widening any allowlist.

Webhook signatures cover raw bytes. The inbox deduplicates message IDs and returns before speech inference. Four failed attempts leave an inbox row with attempts=4 for manual investigation. Successfully processed rows use 5 and clear the raw payload. A network failure after sending can duplicate an outbound reply. Event deduplication prevents a second local booking. No proactive sends, templates or outbound audio. Only inbound-window text and button responses.

## Verification

```powershell
.venv/Scripts/python -m pytest -q
# With both servers running and Chrome installed
cd web
node smoke.mjs
```

Use CHANNEL=msedge for Edge. For the optional paid model test set RUN_LIVE_EVAL=1, INTENT_MODEL and OPENAI_API_KEY in the test process environment. Offline tests use synthetic data, temp databases and mocked HTTP. Do not send real personal data.

## Scope and storage
FastAPI creates the SQLite schema from schema.sql on first use. Sessions, quotes, transcripts, addresses, events, bookings and failed incoming messages can persist in plaintext. No automatic retention or identity management. For disposable local testing stop both backend processes and remove only the test database you created to reset it. Never store credentials in messages. Simulator access uses a developer flag and custom header, not user authentication. The database write lock covers optional model inference. Use only for small private tests.

Public deployment requires policy clearance, consent and escalation processes, production authentication, durable retention and deletion controls, separate workers and concurrency review. PostgreSQL/Supabase, family approvals, operator fulfillment, grocery and ticket services, live providers and payments are outside this focused build.
