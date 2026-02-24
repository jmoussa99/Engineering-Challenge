"""
Transcript recording. Logs each utterance with speaker (Bot / Agent), timestamp,
and text. Saves to JSON and human-readable text after each call.
"""

import json
import os
import time
from pathlib import Path

TRANSCRIPTS_DIR = Path(__file__).resolve().parent.parent / "transcripts"


def ensure_transcripts_dir() -> Path:
    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    return TRANSCRIPTS_DIR


class CallTranscript:
    """In-memory transcript for one call. Append utterances then save."""

    def __init__(self, call_sid: str | None = None, scenario_name: str | None = None) -> None:
        self.call_sid = call_sid or ""
        self.scenario_name = scenario_name or ""
        self.utterances: list[dict] = []
        self.started_at = time.time()

    def append(self, speaker: str, text: str) -> None:
        """Speaker is 'Agent' (their AI) or 'Bot' (our patient)."""
        self.utterances.append({
            "speaker": speaker,
            "text": text.strip(),
            "timestamp": time.time() - self.started_at,
        })

    def to_dict(self) -> dict:
        return {
            "call_sid": self.call_sid,
            "scenario_name": self.scenario_name,
            "duration_seconds": time.time() - self.started_at,
            "utterances": self.utterances,
        }

    def to_text(self) -> str:
        lines = [f"[{u['speaker']}] {u['text']}" for u in self.utterances]
        return "\n".join(lines)

    def save(self, base_name: str | None = None) -> tuple[str, str]:
        """Save to transcripts/ as JSON and .txt. Returns (json_path, txt_path)."""
        ensure_transcripts_dir()
        base = base_name or f"{self.scenario_name or 'call'}_{self.call_sid or int(self.started_at)}"
        base = "".join(c if c.isalnum() or c in "-_" else "_" for c in base)
        json_path = TRANSCRIPTS_DIR / f"{base}.json"
        txt_path = TRANSCRIPTS_DIR / f"{base}.txt"
        with open(json_path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)
        with open(txt_path, "w") as f:
            f.write(self.to_text())
        return str(json_path), str(txt_path)
