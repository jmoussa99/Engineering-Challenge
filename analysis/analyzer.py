"""
Post-call analysis: feed transcripts to an LLM to detect bugs and quality issues
(hallucinations, incorrect info, failure to understand, awkward phrasing, etc.)
and write reports/BUG_REPORT.md.
"""

import json
import os
from pathlib import Path

from openai import AsyncOpenAI

from bot.openai_client import get_async_client, get_analysis_model

TRANSCRIPTS_DIR = Path(__file__).resolve().parent.parent / "transcripts"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"

ANALYSIS_PROMPT = """You are evaluating a phone call between a patient (Bot) and a medical office AI agent (Agent).
Below is the full transcript. Identify any bugs or quality issues in the AGENT's behavior.

Look for:
- Incorrect or made-up information (hallucinations)
- Failure to understand the patient or answer the question
- Awkward, robotic, or inappropriate phrasing
- Broken flow (e.g. not confirming, not taking necessary info)
- Inappropriate responses (e.g. medical advice when not appropriate)
- Missing or wrong next steps

For each issue found, give:
1. Brief description
2. Severity: High / Medium / Low
3. Quote or paraphrase from the transcript

If there are no clear issues, say "No significant issues identified."

Keep the report concise. Output in markdown with clear headings."""


def _load_transcripts() -> list[tuple[str, dict]]:
    """Load all JSON transcripts. Returns list of (base_name, data)."""
    if not TRANSCRIPTS_DIR.exists():
        return []
    out = []
    for p in sorted(TRANSCRIPTS_DIR.glob("*.json")):
        try:
            with open(p) as f:
                data = json.load(f)
            out.append((p.stem, data))
        except Exception:
            pass
    return out


def _format_transcript(data: dict) -> str:
    """Turn transcript dict into readable text."""
    lines = []
    for u in data.get("utterances", []):
        speaker = u.get("speaker", "?")
        text = u.get("text", "")
        lines.append(f"[{speaker}] {text}")
    return "\n".join(lines)


async def _analyze_one(client: AsyncOpenAI, model: str, name: str, data: dict) -> str:
    """Run GPT-4 analysis on one transcript. Returns markdown report section."""
    transcript_text = _format_transcript(data)
    scenario = data.get("scenario_name", "unknown")
    call_sid = data.get("call_sid", "")[:20]
    prompt = f"## Call: {name}\nScenario: {scenario}\nCall SID: {call_sid}\n\nTranscript:\n{transcript_text}"
    full_prompt = ANALYSIS_PROMPT + "\n\n" + prompt
    try:
        resp = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": full_prompt}],
            max_tokens=800,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"Error analyzing: {e}"


def run_analysis() -> None:
    """Load transcripts, run LLM analysis, write reports/BUG_REPORT.md."""
    import asyncio
    transcripts = _load_transcripts()
    if not transcripts:
        print("No transcripts found in", TRANSCRIPTS_DIR)
        return
    client = get_async_client()
    model = get_analysis_model()
    sections = []
    for name, data in transcripts:
        print(f"Analyzing {name} ...")
        section = asyncio.run(_analyze_one(client, model, name, data))
        sections.append(f"# {name}\n\n{section}\n")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_DIR / "BUG_REPORT.md"
    header = "# Bug Report — Voice Bot Call Analysis\n\n"
    header += "Issues identified in the AI agent's responses across test calls.\n\n---\n\n"
    content = header + "\n\n---\n\n".join(sections)
    with open(report_path, "w") as f:
        f.write(content)
    print(f"Wrote {report_path}")
