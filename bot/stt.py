"""
STT: Azure Speech or Deepgram. Consumes mulaw 8kHz audio (Twilio format)
and produces transcriptions. Notifies on final transcript for turn-taking.
Uses Azure Speech when AZURE_SPEECH_KEY is set, otherwise Deepgram.
"""

import asyncio
import os
from collections.abc import Callable, Awaitable

from bot.audio_utils import mulaw_to_pcm_16

TranscriptCallback = Callable[[str], Awaitable[None]]


def _use_azure_speech_stt() -> bool:
    return bool(os.environ.get("AZURE_SPEECH_KEY", "").strip() and os.environ.get("AZURE_SPEECH_REGION", "").strip())


def create_stt():
    """Return an STT instance: Azure Speech if configured, else Deepgram."""
    if _use_azure_speech_stt():
        return AzureSpeechSTT()
    return DeepgramSTT()


class AzureSpeechSTT:
    """
    Azure Speech Services speech-to-text. Feed mulaw 8kHz with write();
    on_final_transcript is called when a final result is recognized.
    """

    def __init__(self) -> None:
        self._key = os.environ.get("AZURE_SPEECH_KEY", "").strip()
        self._region = os.environ.get("AZURE_SPEECH_REGION", "eastus").strip()
        if not self._key:
            raise ValueError("AZURE_SPEECH_KEY is required for Azure Speech STT")
        self._on_final: TranscriptCallback | None = None
        self._recognizer = None
        self._push_stream = None
        self._thread = None
        self._closed = False
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_on_final_transcript(self, callback: TranscriptCallback) -> None:
        self._on_final = callback

    async def start(self) -> None:
        import threading
        import azure.cognitiveservices.speech as speechsdk  # type: ignore[import-not-found]

        self._loop = asyncio.get_running_loop()
        speech_config = speechsdk.SpeechConfig(subscription=self._key, region=self._region)
        wave_format = speechsdk.audio.AudioStreamFormat(samples_per_second=8000, bits_per_sample=16, channels=1)
        self._push_stream = speechsdk.audio.PushAudioInputStream(wave_format)
        audio_config = speechsdk.audio.AudioConfig(stream=self._push_stream)
        self._recognizer = speechsdk.SpeechRecognizer(speech_config=speech_config, audio_config=audio_config)

        def _on_recognized(evt: speechsdk.SpeechRecognitionEventArgs) -> None:
            if evt.result.reason == speechsdk.ResultReason.RecognizedSpeech and evt.result.text:
                text = (evt.result.text or "").strip()
                if text and self._on_final and self._loop and not self._closed:
                    self._loop.call_soon_threadsafe(
                        lambda: asyncio.ensure_future(self._invoke_callback(text))
                    )

        self._recognizer.recognized.connect(_on_recognized)

        def run_recognizer() -> None:
            try:
                self._recognizer.start_continuous_recognition_async().get()
            except Exception:
                pass

        self._thread = threading.Thread(target=run_recognizer, daemon=True)
        self._thread.start()
        await asyncio.sleep(0.3)

    async def _invoke_callback(self, text: str) -> None:
        if self._on_final:
            await self._on_final(text)

    async def write(self, payload: bytes) -> None:
        if self._closed or not self._push_stream:
            return
        pcm = mulaw_to_pcm_16(payload)
        try:
            self._push_stream.write(pcm)
        except Exception:
            pass

    async def stop(self) -> None:
        self._closed = True
        if self._recognizer:
            try:
                self._recognizer.stop_continuous_recognition_async().get()
            except Exception:
                pass
            self._recognizer = None
        if self._push_stream:
            try:
                self._push_stream.close()
            except Exception:
                pass
            self._push_stream = None
        self._thread = None


class DeepgramSTT:
    """
    Async Deepgram live connection. Feed audio with write(); register
    on_final_transcript for when the agent has finished speaking (one utterance).
    """

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key or os.environ.get("DEEPGRAM_API_KEY")
        if not self._api_key:
            raise ValueError("DEEPGRAM_API_KEY is required")
        self._connection = None
        self._on_final: TranscriptCallback | None = None
        self._pending: list[str] = []
        self._listener_task: asyncio.Task | None = None
        self._closed = False

    def set_on_final_transcript(self, callback: TranscriptCallback) -> None:
        self._on_final = callback

    async def start(self) -> None:
        """Open Deepgram live connection with mulaw 8kHz (Twilio format)."""
        from deepgram import AsyncDeepgramClient
        from deepgram.core.events import EventType

        client = AsyncDeepgramClient(self._api_key)
        conn_holder: list = []

        def on_message(message) -> None:
            # Duck-typing: Results have type, channel, channel.alternatives[0].transcript, speech_final
            msg_type = getattr(message, "type", None)
            if msg_type == "Results":
                channel = getattr(message, "channel", None)
                if channel:
                    alts = getattr(channel, "alternatives", []) or []
                    if alts:
                        transcript = (getattr(alts[0], "transcript", None) or "").strip()
                        if transcript:
                            self._pending.append(transcript)
                speech_final = getattr(message, "speech_final", False) or getattr(message, "is_final", False)
                if speech_final and self._pending:
                    full = " ".join(self._pending).strip()
                    self._pending.clear()
                    if full and self._on_final:
                        asyncio.get_event_loop().call_soon_threadsafe(
                            lambda: asyncio.ensure_future(self._invoke_callback(full))
                        )

        async def listener() -> None:
            async with client.listen.v1.connect(
                model="nova-2",
                encoding="mulaw",
                sample_rate="8000",
                punctuate="true",
                interim_results="true",
                utterance_end_ms="1000",
            ) as conn:
                conn_holder.append(conn)
                self._connection = conn
                conn.on(EventType.MESSAGE, on_message)
                await conn.start_listening()

        self._listener_task = asyncio.create_task(listener())
        # Give connection time to open
        for _ in range(30):
            await asyncio.sleep(0.1)
            if conn_holder:
                break

    async def _invoke_callback(self, text: str) -> None:
        if self._on_final:
            await self._on_final(text)

    async def write(self, payload: bytes) -> None:
        """Send raw mulaw audio chunk to Deepgram."""
        if self._closed:
            return
        for _ in range(30):
            if self._connection:
                try:
                    await self._connection.send_media(payload)
                except Exception:
                    pass
                return
            await asyncio.sleep(0.1)

    async def stop(self) -> None:
        """Close the connection."""
        self._closed = True
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
            self._listener_task = None
        self._connection = None
