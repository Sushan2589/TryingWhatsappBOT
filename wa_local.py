"""Isolated Meta test endpoint and worker. Never serve the simulator publicly."""

import os
import re
import sys
from dotenv import dotenv_values
from fastapi import FastAPI


def configure():
    values = dotenv_values(".env.wa", interpolate=False)
    for key in (
        "WA_SECRET",
        "WA_VERIFY",
        "WA_TOKEN",
        "WA_PHONE_ID",
        "WA_VERSION",
        "WA_TESTERS",
    ):
        if not values.get(key):
            raise SystemExit(f"Fill {key} in .env.wa")
    for key, pattern in {
        "WA_VERSION": r"v[0-9]+[.][0-9]+",
        "WA_TESTERS": r"[0-9]{8,15}",
        "WA_PHONE_ID": r"[0-9]+",
    }.items():
        if not re.fullmatch(pattern, values[key]):
            raise SystemExit(f"Invalid {key} in .env.wa")
    os.environ.update(
        {
            k: v
            for k, v in values.items()
            if v and (k.startswith("WA_") or k == "WHISPER_MODEL")
        }
    )
    os.environ.update(SIMULATOR="0", REGION="NP", DB="wa-test.db", INTENT_MODEL="")


def endpoint():
    from api import verify, webhook
    from fastapi.responses import PlainTextResponse

    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.add_api_route(
        "/webhook", verify, methods=["GET"], response_class=PlainTextResponse
    )
    app.add_api_route("/webhook", webhook, methods=["POST"])
    return app


if __name__ == "__main__":
    configure()
    if sys.argv[1:] == ["worker"]:
        import runpy
        from speech import model

        model()
        print("Whisper loaded. Waiting for test messages.", flush=True)
        runpy.run_module("whatsapp", run_name="__main__")
    elif sys.argv[1:] == ["serve"]:
        import uvicorn

        uvicorn.run(endpoint(), host="127.0.0.1", port=8011, access_log=False)
    else:
        raise SystemExit("Choose serve or worker")
