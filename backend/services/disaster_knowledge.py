from __future__ import annotations

from typing import TypedDict


class DisasterGuide(TypedDict):
    explanation: str
    immediate: tuple[str, ...]
    before: tuple[str, ...]
    during: tuple[str, ...]
    after: tuple[str, ...]
    kit: tuple[str, ...]
    warnings: tuple[str, ...]
    official_sources: str


DISASTER_GUIDES: dict[str, DisasterGuide] = {
    "cyclone": {
        "explanation": "Cyclones can bring destructive winds, heavy rain, storm surge, and flooding. I cannot verify whether one is currently affecting your area.",
        "immediate": (
            "Follow official warnings. If told to evacuate, leave promptly using the advised route.",
            "If sheltering, go to a sturdy building's lowest safe interior room, away from windows.",
            "If water is rising, move to higher ground and contact local emergency services if trapped.",
        ),
        "before": (
            "Know your evacuation route and nearest official shelter; plan for children, older adults, pets, and medical needs.",
            "Secure loose outdoor items only if it is safe, and charge phones and power banks.",
            "Store drinking water, ready-to-eat food, medicines, important documents, and a battery radio.",
        ),
        "during": (
            "Stay indoors in a small interior room and monitor official radio or phone alerts.",
            "Keep away from windows and glass; do not go outside during a temporary lull or the eye.",
            "Avoid flooded roads, bridges, coastlines, and downed power lines.",
        ),
        "after": (
            "Wait for the official all-clear before leaving shelter or returning home.",
            "Avoid damaged buildings, floodwater, and fallen wires; report hazards to authorities.",
            "Use safe drinking water and discard food exposed to floodwater or loss of refrigeration.",
        ),
        "kit": (
            "Water and ready-to-eat food for several days; essential medicines and first aid supplies.",
            "Flashlight, spare batteries, battery radio, charged power bank, and phone charger.",
            "ID and copies of key documents in a waterproof pouch, cash, hygiene items, sturdy shoes, and pet supplies.",
        ),
        "warnings": (
            "Do not shelter in a storm-surge or flood-prone area when authorities order evacuation.",
            "Never cross floodwater on foot or in a vehicle; winds can hide debris and electrical hazards.",
        ),
        "official_sources": "Check your local disaster authority and, in India, NDMA (https://ndma.gov.in/) and IMD (https://mausam.imd.gov.in/).",
    },
    "earthquake": {
        "explanation": "Earthquakes can cause shaking, falling objects, building damage, fires, and aftershocks. I cannot verify whether shaking is occurring near you.",
        "immediate": (
            "If shaking now: DROP to your hands and knees, COVER your head and neck under sturdy furniture, and HOLD ON.",
            "If no shelter is nearby, protect your head and neck and move away from windows if you can do so safely.",
            "Outside, move to an open area away from buildings, walls, trees, and power lines. In a vehicle, pull over safely away from structures.",
        ),
        "before": (
            "Secure heavy furniture and water heaters; keep shoes, a flashlight, and a small kit by your bed.",
            "Choose safe cover in each room and practise Drop, Cover, and Hold On with everyone at home.",
            "Know how to contact family and where to meet if communications are disrupted.",
        ),
        "during": (
            "Stay inside if you are inside; do not run outside or use elevators while the ground is shaking.",
            "Protect your head and neck and stay under cover until shaking stops.",
            "If outdoors, stay in the open. If driving, stop safely and remain in the vehicle until shaking ends.",
        ),
        "after": (
            "Expect aftershocks; Drop, Cover, and Hold On again if shaking returns.",
            "Check for injuries and hazards. Leave damaged buildings carefully and use stairs, not elevators.",
            "If you smell gas or see damaged electrical wiring, leave the area, avoid flames and switches, and contact emergency services or the utility.",
        ),
        "kit": (
            "Water, ready-to-eat food, essential medicines, and first aid supplies.",
            "Shoes, flashlight, battery radio, spare batteries, whistle, and charged power bank.",
            "Copies of important documents, cash, hygiene supplies, and items for children or pets.",
        ),
        "warnings": (
            "Do not enter visibly damaged buildings or touch fallen wires.",
            "Do not light matches or operate switches if you suspect a gas leak.",
        ),
        "official_sources": "Check your local disaster authority, NDMA (https://ndma.gov.in/) and NDRF (https://ndrf.gov.in/) in India, or USGS (https://earthquake.usgs.gov/) where applicable.",
    },
    "flood": {
        "explanation": "Floodwater can rise quickly and may hide deep water, debris, contamination, and electrical hazards. I cannot verify local water levels.",
        "immediate": (
            "Move to higher ground immediately and follow evacuation instructions.",
            "If trapped by rising water, move to the highest safe level and call local emergency services; signal for help.",
            "Keep away from floodwater and electrical equipment or wires that may be wet.",
        ),
        "before": (
            "Know local evacuation routes and identify higher ground; keep phones charged and monitor official alerts.",
            "Move medicines, documents, and valuables to a higher level only if there is time and it is safe.",
            "Prepare drinking water, ready-to-eat food, medicines, a flashlight, and a battery radio.",
        ),
        "during": (
            "Leave early when authorities advise evacuation and use the designated route.",
            "Never walk, swim, or drive through floodwater. Turn around and choose another route.",
            "If instructed and safe, switch off electricity at the main breaker; never touch electrical equipment while wet or standing in water.",
        ),
        "after": (
            "Return only when authorities say it is safe; avoid damaged buildings and standing water.",
            "Treat floodwater and possibly affected tap water as unsafe. Follow local instructions for drinking-water treatment.",
            "Do not touch wet electrical equipment or fallen wires; have utilities checked by qualified professionals.",
        ),
        "kit": (
            "Sealed drinking water, ready-to-eat food, essential medicines, and first aid supplies.",
            "Waterproof document pouch, flashlight, battery radio, spare batteries, and power bank.",
            "Sturdy footwear, gloves, hygiene items, and supplies for infants, older adults, and pets.",
        ),
        "warnings": (
            "Never enter floodwater, even if it looks shallow or the road is familiar.",
            "Do not use generators, grills, or fuel-burning equipment indoors or near open windows.",
        ),
        "official_sources": "Follow local flood and evacuation authorities; in India, check NDMA (https://ndma.gov.in/) and NDRF (https://ndrf.gov.in/) advisories.",
    },
    "wildfire": {
        "explanation": "Wildfires can spread quickly and smoke can harm health even far from flames. I cannot verify fire boundaries, air quality, or evacuation zones.",
        "immediate": (
            "If ordered to evacuate, leave immediately using the official route; do not wait to collect belongings.",
            "If you see an approaching fire or feel unsafe, move away from the fire area and contact local emergency services.",
            "If smoke is present, limit exposure and use a well-fitting respirator if available while evacuating; it does not protect against all gases.",
        ),
        "before": (
            "Sign up for local alerts, know more than one evacuation route, and keep a go-bag ready.",
            "Plan for people who need assistance, pets, medicines, and transport.",
            "When there is no immediate danger, keep the area around your home clear of dry leaves and combustible debris.",
        ),
        "during": (
            "Follow evacuation zones and routes from authorities; avoid roads through smoke or fire.",
            "If officials advise sheltering from smoke and no evacuation order applies, stay indoors, close windows and doors, and set ventilation to recirculate if possible.",
            "Keep away from fire lines and do not return to collect belongings.",
        ),
        "after": (
            "Return only after authorities declare the area safe.",
            "Avoid hot spots, unstable trees, damaged power lines, and ash; wear gloves and a well-fitting respirator when cleanup is authorized.",
            "Seek medical help for breathing difficulty, chest pain, confusion, or severe smoke exposure.",
        ),
        "kit": (
            "Water, ready-to-eat food, essential medicines, first aid supplies, and sturdy closed-toe shoes.",
            "Phone, charger, power bank, flashlight, battery radio, and copies of important documents.",
            "Protective clothing, hygiene items, and supplies for children, older adults, and pets.",
        ),
        "warnings": (
            "Do not approach a wildfire to watch, photograph, or retrieve property.",
            "A face covering or cloth is not a substitute for evacuation or a properly fitted respirator.",
        ),
        "official_sources": "Follow local fire and forest authorities and your national disaster management agency, such as NDMA (https://ndma.gov.in/) in India.",
    },
    "landslide": {
        "explanation": "Intense rain, ground cracks, leaning trees or poles, new water seepage, and unusual slope movement can signal landslide danger. I cannot assess a slope remotely.",
        "immediate": (
            "If you notice sudden ground movement, cracking, rumbling, or a fast-moving flow, leave the slope and its path immediately.",
            "Move to stable ground away from the slope and drainage channels; follow official evacuation routes.",
            "Warn others only if you can do so without entering the hazard area, then contact local emergency services.",
        ),
        "before": (
            "During heavy rain, stay alert to official warnings and avoid steep slopes, cliff edges, and channels below slopes.",
            "Plan a route to stable ground and keep essential medicines, documents, and a go-bag accessible.",
            "Report new cracks, leaning structures, or unusual water seepage to local authorities; do not inspect the slope yourself.",
        ),
        "during": (
            "Move away from the slide path immediately; do not cross moving mud, debris, or water.",
            "If indoors and escape is unsafe, take cover away from windows and seek emergency help.",
            "Stay alert for additional movement and follow authorities' instructions.",
        ),
        "after": (
            "Stay away from the slide area; further movement can occur without warning.",
            "Do not enter damaged buildings or approach downed wires; let trained responders assess the site.",
            "Report missing or injured people to responders and follow official re-entry guidance.",
        ),
        "kit": (
            "Water, ready-to-eat food, essential medicines, and first aid supplies.",
            "Flashlight, battery radio, spare batteries, phone, and power bank.",
            "Sturdy shoes, whistle, waterproof documents, cash, and supplies for dependants and pets.",
        ),
        "warnings": (
            "Cracks, tilting trees or poles, rumbling, or sudden muddy water are reasons to move away and seek official help, not to investigate.",
            "Do not return until local authorities say the area is safe.",
        ),
        "official_sources": "Follow local geological and disaster-management authorities; in India, check NDMA (https://ndma.gov.in/) and NDRF (https://ndrf.gov.in/) advisories.",
    },
    "tsunami": {
        "explanation": "A tsunami can follow a strong or long coastal earthquake, an unusual sea-level rise or withdrawal, or a loud ocean roar. I cannot verify a tsunami warning for your location.",
        "immediate": (
            "If you are near the coast and feel a strong or long earthquake, see unusual sea changes, or hear a loud ocean roar, move inland or to high ground immediately.",
            "Follow marked evacuation routes and official instructions; do not wait for a formal alert if natural warning signs are present.",
            "If already in a safe inland or high location, stay there and monitor official updates.",
        ),
        "before": (
            "Know whether you are in a coastal evacuation zone and identify routes to high ground or inland.",
            "Practise the route on foot and plan for children, older adults, people with disabilities, and pets.",
            "Keep a grab-and-go kit ready and know how local tsunami alerts are delivered.",
        ),
        "during": (
            "Move away from beaches, harbours, rivers, and low-lying coastal areas to high ground or inland.",
            "Follow official evacuation routes and do not go toward the shore to watch waves.",
            "If evacuation is not possible, follow local vertical-evacuation instructions for a sturdy, tall structure.",
        ),
        "after": (
            "Stay in a safe location until officials give an all-clear; multiple waves may arrive over hours.",
            "Keep away from the shore, flooded areas, damaged structures, and downed power lines.",
            "Use safe drinking water and follow official instructions before returning or helping with cleanup.",
        ),
        "kit": (
            "Water, ready-to-eat food, essential medicines, and first aid supplies.",
            "Battery radio, flashlight, spare batteries, charged phone and power bank.",
            "Waterproof copies of documents, cash, sturdy shoes, hygiene items, and supplies for dependants and pets.",
        ),
        "warnings": (
            "Never go to the beach to watch tsunami waves or return between waves.",
            "Natural warning signs require immediate movement to safety; do not wait to collect belongings.",
        ),
        "official_sources": "Follow local tsunami warning authorities; in India, check NDMA (https://ndma.gov.in/) and INCOIS (https://incois.gov.in/) advisories.",
    },
}


GENERAL_KIT = (
    "Water and ready-to-eat food for several days.",
    "Essential medicines, first aid supplies, and copies of important documents.",
    "Flashlight, battery radio, spare batteries, phone charger, and power bank.",
    "Cash, hygiene items, sturdy shoes, and supplies for children, older adults, and pets.",
)

SAFETY_FOOTER = (
    "This is general safety guidance, not a verified live alert or a guarantee that an area is safe. "
    "Follow government and local disaster-management instructions. "
    "For immediate danger, contact local emergency services; in India, call 112 where applicable."
)
