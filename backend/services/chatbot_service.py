from __future__ import annotations

import re

from backend.services.disaster_knowledge import (
    DISASTER_GUIDES,
    GENERAL_KIT,
    SAFETY_FOOTER,
    DisasterGuide,
)


_DISASTER_KEYWORDS: dict[str, tuple[str, ...]] = {
    "tsunami": ("tsunami", "tidal wave", "ocean roar", "sea suddenly recedes"),
    "landslide": (
        "landslide",
        "mudslide",
        "slope",
        "crack",
        "ground crack",
        "cracks near",
        "cracks in the ground",
        "leaning tree",
        "muddy water from",
    ),
    "wildfire": (
        "wildfire",
        "forest fire",
        "bushfire",
        "smoke from fire",
        "wild fire",
        "fire nearby",
        "fire near",
        "on fire",
        "fire is approaching",
    ),
    "earthquake": (
        "earthquake",
        "aftershock",
        "tremor",
        "drop cover hold",
        "drop cover and hold",
        "shaking ground",
    ),
    "flood": (
        "flood",
        "floodwater",
        "flash flood",
        "water is rising",
        "rising water",
        "river overflow",
    ),
    "cyclone": ("cyclone", "hurricane", "typhoon", "tropical storm", "storm surge"),
}


def _identify_disaster(message: str) -> str | None:
    for disaster, keywords in _DISASTER_KEYWORDS.items():
        if any(keyword in message for keyword in keywords):
            return disaster
    return None


def _format_list(items: tuple[str, ...]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _format_guide(disaster: str, guide: DisasterGuide) -> str:
    return (
        f"Disaster: {disaster.title()}\n\n"
        "Current situation / explanation:\n"
        f"{guide['explanation']}\n\n"
        "Immediate safety actions (if this is happening now):\n"
        f"{_format_list(guide['immediate'])}\n\n"
        "Before the disaster:\n"
        f"{_format_list(guide['before'])}\n\n"
        "During the disaster:\n"
        f"{_format_list(guide['during'])}\n\n"
        "After the disaster:\n"
        f"{_format_list(guide['after'])}\n\n"
        "Emergency kit:\n"
        f"{_format_list(guide['kit'])}\n\n"
        "Important warnings:\n"
        f"{_format_list(guide['warnings'])}\n\n"
        f"Official information: {guide['official_sources']}\n\n"
        f"{SAFETY_FOOTER}"
    )


def _general_kit_response() -> str:
    return (
        "Emergency kit checklist\n\n"
        "Keep these items together in a waterproof, easy-to-carry bag:\n"
        f"{_format_list(GENERAL_KIT)}\n\n"
        "Review medicines, documents, batteries, and family needs regularly. "
        "Follow local authorities' advice about supplies for your area.\n\n"
        f"{SAFETY_FOOTER}"
    )


def _general_emergency_response() -> str:
    return (
        "General disaster safety\n\n"
        "Current situation / explanation:\n"
        "I cannot verify live conditions or alerts for your location.\n\n"
        "Immediate safety actions:\n"
        "- Move away from immediate danger and follow evacuation instructions from local authorities.\n"
        "- Contact local emergency services if someone is injured, trapped, or in immediate danger.\n"
        "- Keep away from floodwater, damaged buildings, downed wires, fire, and other active hazards.\n"
        "- Take essential medicines and your emergency kit only if it is safe to do so.\n\n"
        "Before an emergency:\n"
        "- Make a family communication and meeting plan; identify accessible evacuation routes and shelters.\n"
        "- Prepare water, food, medicines, first aid, a flashlight, radio, batteries, documents, and chargers.\n\n"
        "After an emergency:\n"
        "- Return only when authorities say it is safe and avoid damaged or restricted areas.\n"
        "- Use official updates and seek medical help for injuries or serious symptoms.\n\n"
        f"Emergency kit:\n{_format_list(GENERAL_KIT)}\n\n"
        f"Important warning: {SAFETY_FOOTER}"
    )


def respond_to_message(message: str) -> str:
    """Return local, safety-focused guidance without sending chat data to an external service."""
    normalized = " ".join(re.sub(r"[^a-z0-9\s]", " ", message.lower()).split())
    if not normalized:
        return "Please enter a disaster-safety question or choose one of the suggested topics."

    disaster = _identify_disaster(normalized)
    if disaster:
        return _format_guide(disaster, DISASTER_GUIDES[disaster])

    if any(term in normalized for term in ("kit", "go bag", "go-bag", "supplies")):
        return _general_kit_response()

    if any(term in normalized for term in ("during a disaster", "during an emergency", "emergency now")):
        return _general_emergency_response()

    if any(
        term in normalized
        for term in ("trapped", "injured", "cannot breathe", "cant breathe", "need rescue", "in immediate danger")
    ):
        return _general_emergency_response()

    return (
        "I can help with practical safety guidance for cyclones, earthquakes, floods, "
        "wildfires, landslides, and tsunamis, as well as general emergency preparedness.\n\n"
        "I cannot verify live conditions, alerts, or whether a specific area is safe.\n\n"
        "Tell me which hazard you mean and whether you need help before, during, or after it. "
        "For example: \"There is heavy rain and a crack near my house\" or \"What should I do during a tsunami?\"\n\n"
        f"{SAFETY_FOOTER}"
    )
