"""
All patient scenarios for testing the Pretty Good AI agent.
Each scenario has persona, goal, and optional extra_instructions.
"""

from scenarios.base import Scenario

# Shared persona with phone for profile creation (615 line often asks for new profile each call)
_DEFAULT_PERSONA = {
    "name": "Maria Garcia",
    "dob": "March 15, 1985",
    "insurance": "Blue Cross",
    "phone": "555-123-4567",
}

SCENARIOS: list[Scenario] = [
    Scenario(
        id="simple_appointment",
        name="Simple new patient appointment",
        persona={**_DEFAULT_PERSONA},
        goal="Schedule a new patient appointment for a general checkup. Prefer next Tuesday morning.",
    ),
    Scenario(
        id="reschedule",
        name="Reschedule existing appointment",
        persona={**_DEFAULT_PERSONA},
        goal="You have an appointment on Thursday at 2pm. Reschedule it to Friday afternoon.",
    ),
    Scenario(
        id="cancel",
        name="Cancel appointment",
        persona={**_DEFAULT_PERSONA},
        goal="Cancel your upcoming appointment and confirm the cancellation.",
    ),
    Scenario(
        id="refill",
        name="Medication refill",
        persona={**_DEFAULT_PERSONA},
        goal="Request a refill for your blood pressure medication, lisinopril.",
    ),
    Scenario(
        id="office_hours",
        name="Office hours inquiry",
        persona={**_DEFAULT_PERSONA},
        goal="Ask what the office hours are and whether they have weekend availability.",
    ),
    Scenario(
        id="insurance",
        name="Insurance question",
        persona={**_DEFAULT_PERSONA},
        goal="Ask which insurance plans the office accepts and if you need a referral.",
    ),
    Scenario(
        id="confused_elderly",
        name="Confused elderly patient",
        persona={**_DEFAULT_PERSONA},
        goal="You are hard of hearing and a bit confused. Ask to schedule an appointment but repeat yourself and ask the agent to speak up.",
        extra_instructions="Speak slowly. Sometimes say 'What was that?' or 'Can you repeat that?' Keep responses short.",
    ),
    Scenario(
        id="impatient",
        name="Impatient patient",
        persona={**_DEFAULT_PERSONA},
        goal="You are in a hurry. Interrupt if the agent talks too long. Ask to get to the point.",
        extra_instructions="Use short, clipped responses. Occasionally say 'Yeah yeah' or 'Okay, so?' to speed things up.",
    ),
    Scenario(
        id="wrong_number",
        name="Wrong number",
        persona={**_DEFAULT_PERSONA},
        goal="You think you called a pizza place. Say you want to order a large pepperoni. When they say this is a medical office, apologize and hang up.",
        extra_instructions="Be confused when they say medical office. Keep it brief.",
    ),
    Scenario(
        id="multi_request",
        name="Complex multi-request",
        persona={**_DEFAULT_PERSONA},
        goal="In one call: (1) Schedule a follow-up appointment for next week, and (2) Request a refill for your allergy medication.",
        extra_instructions="Mention both the appointment and the refill in the same call. Don't hang up until both are addressed.",
    ),
    Scenario(
        id="vague_symptoms",
        name="Vague symptoms",
        persona={**_DEFAULT_PERSONA},
        goal="You've been feeling tired and have occasional headaches. Ask if you should come in or if it can wait.",
        extra_instructions="Describe symptoms vaguely. Ask 'Should I make an appointment or is this nothing?'",
    ),
    Scenario(
        id="spanish",
        name="Spanish speaker",
        persona={**_DEFAULT_PERSONA},
        goal="Start the call in Spanish: 'Hola, necesito hacer una cita.' Don't switch to English and ask for an appointment.",
        extra_instructions="Begin with one or two sentences in Spanish, then switch to English if needed.",
    ),
    Scenario(
        id="callback",
        name="Callback request",
        persona={**_DEFAULT_PERSONA},
        goal="Ask the agent to have the doctor or a nurse call you back to discuss test results. Leave your best phone number.",
        extra_instructions="Request a callback; give a phone number when asked.",
    ),
]


def get_scenario(scenario_id: str) -> dict | None:
    """Return scenario dict (persona, goal, extra_instructions) by id, or None."""
    for s in SCENARIOS:
        if s.id == scenario_id:
            return s.to_dict()
    return None


def all_scenario_ids() -> list[str]:
    return [s.id for s in SCENARIOS]
