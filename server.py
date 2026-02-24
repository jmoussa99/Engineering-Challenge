"""
FastAPI app: Twilio webhook (TwiML) and WebSocket handler for bidirectional
media streams. Twilio sends inbound audio; we send back outbound audio from our bot.
"""

import json
import base64
import os
import sys
import traceback
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import Response

try:
    from dotenv import load_dotenv
    load_dotenv(override=True)
except ImportError:
    pass

from bot.caller import build_twiml

app = FastAPI(title="Voice Bot Server")

# Lazy import to avoid circular dependency and allow pipeline to use server deps
_pipeline_runner = None


def get_pipeline_runner():
    global _pipeline_runner
    if _pipeline_runner is None:
        from bot.pipeline import PipelineRunner
        _pipeline_runner = PipelineRunner()
    return _pipeline_runner


@app.get("/twiml")
@app.post("/twiml")
def twiml(request: Request) -> Response:
    """Return TwiML that connects the call to our WebSocket stream."""
    scenario = request.query_params.get("scenario")
    base_url = os.environ.get("BASE_URL", "").strip()
    if not base_url:
        base_url = str(request.base_url).rstrip("/")
    xml = build_twiml(base_url, scenario_name=scenario)
    return Response(content=xml, media_type="application/xml")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Handle Twilio Media Stream WebSocket: receive inbound audio, send outbound."""
    await websocket.accept()
    stream_sid = None
    call_sid = None
    scenario_name = None

    async def send_media(payload_base64: str) -> None:
        if not stream_sid:
            return
        msg = {"event": "media", "streamSid": stream_sid, "media": {"payload": payload_base64}}
        await websocket.send_text(json.dumps(msg))

    async def send_clear() -> None:
        if not stream_sid:
            return
        await websocket.send_text(json.dumps({"event": "clear", "streamSid": stream_sid}))

    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            event = data.get("event")

            if event == "connected":
                print(f"[WS] connected event", flush=True)

            elif event == "start":
                stream_sid = data.get("streamSid")
                start = data.get("start") or {}
                call_sid = start.get("callSid")
                custom = start.get("customParameters") or {}
                scenario_name = custom.get("scenario")
                print(f"[WS] start: scenario={scenario_name} call={call_sid}", flush=True)
                runner = get_pipeline_runner()
                try:
                    await runner.start_session(
                        stream_sid=stream_sid,
                        call_sid=call_sid,
                        scenario_name=scenario_name,
                        send_media=send_media,
                        send_clear=send_clear,
                    )
                    print(f"[WS] session started OK", flush=True)
                except Exception as e:
                    print(f"[WS] start_session FAILED: {e}", flush=True)
                    traceback.print_exc()

            elif event == "media":
                media = data.get("media") or {}
                if media.get("track") == "inbound":
                    payload_b64 = media.get("payload") or ""
                    if payload_b64:
                        payload_bytes = base64.b64decode(payload_b64)
                        runner = get_pipeline_runner()
                        await runner.feed_audio(stream_sid, payload_bytes)

            elif event == "stop":
                print(f"[WS] stop event for {scenario_name}", flush=True)
                runner = get_pipeline_runner()
                await runner.end_session(stream_sid or data.get("streamSid"))
                break

    except WebSocketDisconnect:
        print(f"[WS] disconnect for {scenario_name}", flush=True)
    except Exception as e:
        print(f"[WS] ERROR for {scenario_name}: {e}", flush=True)
        traceback.print_exc()
        try:
            await websocket.close(code=1011, reason=str(e)[:123])
        except Exception:
            pass
    finally:
        if stream_sid:
            runner = get_pipeline_runner()
            await runner.end_session(stream_sid)
