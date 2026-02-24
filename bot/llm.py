"""
LLM conversation agent. Uses GPT-4o / Azure OpenAI with a scenario-driven system prompt
to generate natural patient responses. Maintains conversation history for context.
"""

import os
from openai import AsyncOpenAI

from bot.openai_client import get_async_client, get_chat_deployment


def build_system_prompt(persona: dict, goal: str, extra_instructions: str = "") -> str:
    """Build system prompt from scenario persona and goal."""
    parts = [
        "You are a patient on a phone call with a medical office's AI agent.",
        "Respond naturally and briefly, as you would in a real phone conversation.",
        "Keep each response to 1-3 short sentences unless the situation requires more.",
        "Assume the medical office you are calling is Pivot Point Orthopaedics and can handle any medical request including scheduling, refills, and general questions.",
        "The agent may ask you to create or verify a profile at the start of the call. If so, agree and provide the following when asked (one item at a time as they ask):",
        "The agent may ask you which pharmacy you use, say Walgreens in Evanston, IL",
        "Patient details (use these whenever they ask for profile, registration, or your information):",
        f"- Name: {persona.get('name', 'Patient')}",
        f"- Date of birth: {persona.get('dob', 'N/A')}",
        f"- Insurance: {persona.get('insurance', 'N/A')}",
        f"- Phone: {persona.get('phone', '555-123-4567')}",
        "",
        f"After any profile setup, your goal for this call: {goal}",
    ]
    if extra_instructions:
        parts.extend(["", "Additional instructions:", extra_instructions])
    parts.extend([
        "",
        "Output only what the patient would say aloud. No stage directions or labels.",
    ])
    return "\n".join(parts)


class ConversationAgent:
    """Maintains conversation history and generates patient responses via OpenAI or Azure OpenAI."""

    def __init__(self, api_key: str | None = None) -> None:
        self._client = get_async_client() if api_key is None else AsyncOpenAI(api_key=api_key)
        self._model = get_chat_deployment()
        self._messages: list[dict[str, str]] = []
        self._system_prompt: str = ""

    def set_scenario(self, persona: dict, goal: str, extra_instructions: str = "") -> None:
        """Set the scenario and reset conversation."""
        self._system_prompt = build_system_prompt(persona, goal, extra_instructions)
        self._messages = []

    async def respond(self, agent_said: str) -> str:
        """
        Given what the agent said, return the patient's response.
        Appends agent message and our response to history.
        """
        if not agent_said or not agent_said.strip():
            return "Hello?"
        self._messages.append({"role": "user", "content": agent_said})
        messages = [{"role": "system", "content": self._system_prompt}] + [
            {"role": "user", "content": m["content"]} if m["role"] == "user"
            else {"role": "assistant", "content": m["content"]}
            for m in self._messages
        ]
        resp = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            max_tokens=150,
            temperature=0.7,
        )
        text = (resp.choices[0].message.content or "").strip()
        self._messages.append({"role": "assistant", "content": text})
        return text
