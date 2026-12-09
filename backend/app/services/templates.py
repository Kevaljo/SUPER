import re

# Templates keep medicine name, exact dosage and food/timing wording separate so
# the numbers come straight from the verified (staff-edited) structured data.
TEMPLATES: dict[str, dict[str, str]] = {
    "hi": {
        "take": "{name} {dosage} — {schedule}",
        "morning": "सुबह",
        "afternoon": "दोपहर",
        "evening": "शाम",
        "night": "रात को",
        "before_food": "भोजन से पहले",
        "after_food": "भोजन के बाद",
        "schedule_join": " और ",
        "parts_join": ", ",
        "one": "एक बार",
        "two": "दो बार",
        "three": "तीन बार",
        "four": "चार बार",
        "as_needed": "जरूरत पड़ने पर लें",
        "daily": "रोज़",
        "purpose": "यह दवा {purpose}।",
        "greeting": "आपकी दवा और देखभाल की जानकारी",
        "listen_all": "अपनी भाषा में सुनें",
        "precautions_title": "सावधानियाँ और आराम",
        "follow_up_title": "डॉक्टर से जांच",
        "duration": "{value} तक",
        "days": "दिन",
        "weeks": "हफ्ते",
        "months": "महीने",
    },
    "gu": {
        "take": "{name} {dosage} — {schedule}",
        "morning": "સવારે",
        "afternoon": "બપોરે",
        "evening": "સાંજે",
        "night": "રાત્રે",
        "before_food": "જમ્યા પહેલાં",
        "after_food": "જમ્યા પછી",
        "schedule_join": " અને ",
        "parts_join": ", ",
        "one": "એક વખત",
        "two": "બે વખત",
        "three": "ત્રણ વખત",
        "four": "ચાર વખત",
        "as_needed": "જરૂર પડે ત્યારે લો",
        "daily": "રોજ",
        "purpose": "આ દવા {purpose}.",
        "greeting": "તમારી દવા અને સંભાળની માહિતી",
        "listen_all": "તમારી ભાષામાં સાંભળો",
        "precautions_title": "સાવધાની અને આરામ",
        "follow_up_title": "ડૉક્ટરની મુલાકાત",
        "duration": "{value} સુધી",
        "days": "દિવસ",
        "weeks": "અઠવાડિયા",
        "months": "મહિના",
    },
    "en": {
        "take": "{name} {dosage} — {schedule}",
        "morning": "in the morning",
        "afternoon": "in the afternoon",
        "evening": "in the evening",
        "night": "at night",
        "before_food": "before food",
        "after_food": "after food",
        "schedule_join": " and ",
        "parts_join": "; ",
        "one": "once",
        "two": "twice",
        "three": "three times",
        "four": "four times",
        "as_needed": "only when needed",
        "daily": "a day",
        "purpose": "This medicine helps {purpose}.",
        "greeting": "Your medicine and care guide",
        "listen_all": "Listen to all instructions",
        "precautions_title": "Precautions & Rest",
        "follow_up_title": "Doctor Visit",
        "duration": "for {value}",
        "days": "day(s)",
        "weeks": "week(s)",
        "months": "month(s)",
    },
}

NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four"}
WEEKDAY = re.compile(r"(?i)\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")


def _duration(med_duration: str, t: dict[str, str], lang: str) -> str:
    if not med_duration:
        return ""
    match = re.search(r"(\d+)\s*(days?|weeks?|months?|d|w|m)\b", med_duration, re.IGNORECASE)
    if not match:
        return med_duration
    value = match.group(1)
    unit = match.group(2).lower()
    if unit.startswith("d"):
        unit_key = "days"
    elif unit.startswith("w"):
        unit_key = "weeks"
    else:
        unit_key = "months"
    return t["duration"].format(value=f"{value} {t[unit_key]}")


def medicine_sentence(med, lang: str) -> str:
    t = TEMPLATES[lang]
    schedule = []
    if med.schedule:
        if "as_needed" in med.schedule:
            schedule.append(t["as_needed"])
        else:
            slots = [s for s in med.schedule if s in ("morning", "afternoon", "evening", "night")]
            if slots:
                times = NUMBER_WORDS.get(len(slots))
                time_text = t[times] if times else f"{len(slots)}"
                schedule.append(
                    f"{t['schedule_join'].join(t[s] for s in slots)}, {time_text} {t['daily']}"
                )
    food = t["before_food"] if med.before_food else t["after_food"] if med.after_food else ""
    if food:
        schedule.append(food)
    if not schedule:
        schedule.append(med.frequency_meaning or t["as_needed"])
    duration = _duration(med.duration, t, lang)
    sentence = t["take"].format(name=med.name, dosage=med.dosage, schedule=t["parts_join"].join(schedule))
    if duration:
        sentence = f"{sentence} ({duration})"
    return sentence.strip().rstrip(".") + "."


def plain_text(items: list[str], lang: str) -> list[str]:
    """Translate-free fallback used only when the translation provider is down."""
    return [i for i in items if i.strip()]


def build_corpus(lang: str, medications: list, precautions: list[str], follow_up: list[str]) -> str:
    t = TEMPLATES[lang]
    lines = [medicine_sentence(m, lang) for m in medications]
    lines.extend(precautions)
    lines.extend(follow_up)
    return "\n".join(lines)


def heading(lang: str, key: str) -> str:
    return TEMPLATES[lang][key]
