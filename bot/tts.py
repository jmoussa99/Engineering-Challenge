"""
TTS wrapper: Azure Speech or OpenAI. Converts LLM text to speech and then to
mulaw 8kHz for Twilio's media stream. Uses Azure Speech when AZURE_SPEECH_*
env vars are set, otherwise OpenAI TTS.
"""

import asyncio
import io
import os
import struct

# Twilio expects mulaw 8kHz mono
TARGET_RATE = 8000
TARGET_CHANNELS = 1

# G.711 mu-law encoding table (ITU-T G.711)
_ULAW_EXPONENT = [
    0, 0, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3,
    4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4,
    5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
    5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
]


def _linear_to_ulaw(sample: int) -> int:
    """Convert 16-bit linear PCM sample to 8-bit mu-law."""
    if sample < 0:
        sign = 0x80
        sample = -sample
    else:
        sign = 0
    if sample > 32635:
        sample = 32635
    sample += 0x84
    exponent = _ULAW_EXPONENT[(sample >> 7) & 0xFF]
    mantissa = (sample >> (exponent + 3)) & 0x0F
    ulaw = ~(sign | (exponent << 4) | mantissa) & 0xFF
    return ulaw


def _pcm_16_to_mulaw(pcm_bytes: bytes) -> bytes:
    """Convert 16-bit little-endian PCM to 8-bit mu-law."""
    n = len(pcm_bytes) // 2
    out = bytearray(n)
    for i in range(n):
        sample = struct.unpack_from("<h", pcm_bytes, i * 2)[0]
        out[i] = _linear_to_ulaw(sample)
    return bytes(out)


def _azure_speech_sync(text: str, key: str, region: str, voice: str) -> bytes:
    """Synchronous Azure Speech TTS; returns 8kHz 16-bit PCM. Run via asyncio.to_thread."""
    import azure.cognitiveservices.speech as speechsdk
    config = speechsdk.SpeechConfig(subscription=key, region=region)
    config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Raw8Khz16BitMonoPcm
    )
    if voice:
        config.speech_synthesis_voice_name = voice
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=config, audio_config=None)
    result = synthesizer.speak_text_async(text).get()
    if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        return b""
    return result.audio_data


async def _openai_tts(text: str, api_key: str | None, voice: str, model: str) -> bytes:
    """OpenAI TTS then resample to 8kHz and convert to mulaw."""
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=api_key or os.environ.get("OPENAI_API_KEY"))
    resp = await client.audio.speech.create(
        model=model,
        voice=voice,
        input=text.strip(),
        response_format="wav",
    )
    wav_data = resp.content or b""
    if not wav_data:
        return b""
    try:
        from pydub import AudioSegment
    except ImportError:
        return b""
    audio = AudioSegment.from_wav(io.BytesIO(wav_data))
    audio = audio.set_frame_rate(TARGET_RATE).set_channels(TARGET_CHANNELS)
    return _pcm_16_to_mulaw(audio.raw_data)


async def text_to_mulaw(
    text: str,
    api_key: str | None = None,
    voice: str = "alloy",
    model: str = "tts-1",
) -> bytes:
    """
    Convert text to mulaw 8kHz mono audio suitable for Twilio.
    Uses Azure Speech when AZURE_SPEECH_KEY is set, otherwise OpenAI TTS.
    """
    if not text or not text.strip():
        return b""
    text = text.strip()
    speech_key = os.environ.get("AZURE_SPEECH_KEY", "").strip()
    speech_region = os.environ.get("AZURE_SPEECH_REGION", "eastus").strip()
    if speech_key and speech_region:
        # Azure Speech: 8kHz PCM directly, then to mulaw
        azure_voice = os.environ.get("AZURE_SPEECH_VOICE", "en-US-JennyNeural")
        pcm = await asyncio.to_thread(
            _azure_speech_sync, text, speech_key, speech_region, azure_voice
        )
        return _pcm_16_to_mulaw(pcm) if pcm else b""
    return await _openai_tts(text, api_key, voice, model)
