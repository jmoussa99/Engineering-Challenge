"""
Base scenario type. A scenario has a unique id, persona (name, dob, insurance),
goal (what the patient wants), and optional extra_instructions for edge-case behavior.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Scenario:
    id: str
    name: str
    persona: dict[str, str]
    goal: str
    extra_instructions: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "persona": self.persona,
            "goal": self.goal,
            "extra_instructions": self.extra_instructions,
        }
