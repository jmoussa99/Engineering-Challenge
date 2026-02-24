"""
Shared audio format conversion. Mulaw (G.711) <-> 16-bit PCM for Twilio/Azure.
"""

import struct


def _ulaw_to_linear(u: int) -> int:
    """Decode one 8-bit u-law sample to 16-bit linear (ITU-T G.711)."""
    u = (~u) & 0xFF
    sign = u & 0x80
    exponent = (u >> 4) & 0x07
    mantissa = u & 0x0F
    sample = ((mantissa << 3) + 0x84) << exponent
    sample -= 0x84
    sample = -sample if sign else sample
    return max(-32768, min(32767, sample))


def mulaw_to_pcm_16(mulaw_bytes: bytes) -> bytes:
    """Convert 8-bit mu-law to 16-bit little-endian PCM (8 kHz mono)."""
    out = bytearray(len(mulaw_bytes) * 2)
    for i, u in enumerate(mulaw_bytes):
        sample = _ulaw_to_linear(u)
        struct.pack_into("<h", out, i * 2, sample)
    return bytes(out)
