"""
Twilio outbound call initiation. Initiates a call to the test line and
connects it to our WebSocket for bidirectional media streaming.
"""

import os
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Connect, Stream


def get_twiml_stream_url(base_url: str) -> str:
    """Convert BASE_URL (https) to wss URL for the WebSocket stream."""
    url = (base_url or "").strip().lower()
    if url.startswith("https://"):
        return url.replace("https://", "wss://", 1).rstrip("/") + "/ws"
    if url.startswith("http://"):
        return url.replace("http://", "ws://", 1).rstrip("/") + "/ws"
    return (url or "wss://localhost/ws").rstrip("/") + ("/ws" if not url.endswith("/ws") else "")


def build_twiml(base_url: str, scenario_name: str | None = None) -> str:
    """
    Build TwiML that connects the call to our WebSocket for bidirectional
    media. Twilio will stream inbound audio to us and play our outbound audio.
    """
    ws_url = get_twiml_stream_url(base_url)
    response = VoiceResponse()
    connect = Connect()
    stream = Stream(url=ws_url)
    if scenario_name:
        stream.parameter(name="scenario", value=scenario_name)
    connect.append(stream)
    response.append(connect)
    # If WebSocket closes, say goodbye and hang up
    response.say("The call has ended. Goodbye.")
    response.hangup()
    return str(response)


def initiate_call(
    to_number: str,
    from_number: str,
    twiml_url: str,
    account_sid: str | None = None,
    auth_token: str | None = None,
) -> str:
    """
    Initiate an outbound call. Twilio will request twiml_url to get TwiML,
    then connect the call to the Stream WebSocket.
    Returns the call SID.
    """
    account_sid = account_sid or os.environ.get("TWILIO_ACCOUNT_SID")
    auth_token = auth_token or os.environ.get("TWILIO_AUTH_TOKEN")
    if not account_sid or not auth_token:
        raise ValueError("TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN must be set")
    client = Client(account_sid, auth_token)
    call = client.calls.create(to=to_number, from_=from_number, url=twiml_url)
    return call.sid
