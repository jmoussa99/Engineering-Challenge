"""
Real-time audio pipeline: STT -> LLM -> TTS. Orchestrates turn-taking and
sending audio back to Twilio. Sessions are keyed by stream_sid.
"""

import asyncio
import base64
import logging
from collections.abc import Callable, Awaitable

from bot.stt import create_stt
from bot.llm import ConversationAgent
from bot import tts as tts_module
from bot.transcript import CallTranscript

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

SendMedia = Callable[[str], Awaitable[None]]
SendClear = Callable[[], Awaitable[None]]

# Chunk size for sending audio to Twilio (send in small chunks for smoother playback)
MEDIA_CHUNK_SIZE = 640


async def _send_mulaw_audio(send_media: SendMedia, send_clear: SendClear, mulaw_bytes: bytes) -> None:
    """Send mulaw audio in base64 chunks to Twilio."""
    await send_clear()
    for i in range(0, len(mulaw_bytes), MEDIA_CHUNK_SIZE):
        chunk = mulaw_bytes[i : i + MEDIA_CHUNK_SIZE]
        b64 = base64.b64encode(chunk).decode("ascii")
        await send_media(b64)


class PipelineRunner:
    """Manages per-call pipeline: STT, LLM, TTS, transcript."""

    def __init__(self) -> None:
        self._sessions: dict[str, dict] = {}

    async def start_session(
        self,
        stream_sid: str,
        call_sid: str | None,
        scenario_name: str | None,
        send_media: SendMedia,
        send_clear: SendClear,
    ) -> None:
        """Start a new call session: load scenario, create STT/LLM/transcript, start STT."""
        scenario = self._get_scenario(scenario_name)
        persona = scenario.get("persona", {"name": "Patient", "dob": "N/A", "insurance": "N/A", "phone": "555-123-4567"})
        goal = scenario.get("goal", "Have a general inquiry.")
        extra = scenario.get("extra_instructions", "")

        transcript = CallTranscript(call_sid=call_sid or "", scenario_name=scenario_name or "")
        llm = ConversationAgent()
        llm.set_scenario(persona, goal, extra)

        stt = create_stt()
        session = {
            "call_sid": call_sid,
            "scenario_name": scenario_name,
            "send_media": send_media,
            "send_clear": send_clear,
            "stt": stt,
            "llm": llm,
            "transcript": transcript,
            "lock": asyncio.Lock(),
        }
        self._sessions[stream_sid] = session

        async def on_final_transcript(agent_text: str) -> None:
            if not agent_text.strip():
                return
            logger.info("[%s] STT recognized: %s", scenario_name, agent_text)
            async with session["lock"]:
                session["transcript"].append("Agent", agent_text)
                try:
                    patient_text = await session["llm"].respond(agent_text)
                    logger.info("[%s] LLM response: %s", scenario_name, patient_text)
                except Exception as e:
                    logger.error("[%s] LLM error: %s", scenario_name, e, exc_info=True)
                    patient_text = "I'm sorry, could you repeat that?"
                if patient_text:
                    session["transcript"].append("Bot", patient_text)
                    try:
                        mulaw_audio = await tts_module.text_to_mulaw(patient_text)
                        if mulaw_audio:
                            logger.info("[%s] TTS produced %d bytes", scenario_name, len(mulaw_audio))
                            await _send_mulaw_audio(
                                session["send_media"],
                                session["send_clear"],
                                mulaw_audio,
                            )
                        else:
                            logger.warning("[%s] TTS returned empty audio", scenario_name)
                    except Exception as e:
                        logger.error("[%s] TTS error: %s", scenario_name, e, exc_info=True)

        stt.set_on_final_transcript(on_final_transcript)
        logger.info("[%s] Starting STT...", scenario_name)
        await stt.start()
        logger.info("[%s] STT started, session ready", scenario_name)

    def _get_scenario(self, name: str | None) -> dict:
        """Load scenario by name. Returns dict with persona, goal, extra_instructions."""
        if not name:
            return {}
        try:
            from scenarios.definitions import get_scenario
            return get_scenario(name) or {}
        except Exception:
            return {}

    async def feed_audio(self, stream_sid: str, payload: bytes) -> None:
        """Forward inbound audio to STT (Azure Speech or Deepgram)."""
        session = self._sessions.get(stream_sid)
        if not session:
            return
        await session["stt"].write(payload)

    async def end_session(self, stream_sid: str | None) -> None:
        """Stop STT, save transcript, clean up."""
        if not stream_sid:
            return
        session = self._sessions.pop(stream_sid, None)
        if not session:
            return
        scenario_name = session.get("scenario_name", "?")
        stt = session.get("stt")
        if stt:
            await stt.stop()
        transcript = session.get("transcript")
        if transcript:
            logger.info("[%s] Saving transcript (%d utterances)", scenario_name, len(transcript.utterances))
            try:
                paths = transcript.save()
                logger.info("[%s] Saved: %s", scenario_name, paths)
            except Exception as e:
                logger.error("[%s] Failed to save transcript: %s", scenario_name, e, exc_info=True)
