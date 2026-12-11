"""Safety-first, rule-based medicine parser and simplifier.

No generative model is used on dosage data. Every abbreviation must exist in
`data/medical_dictionary.json`; anything unknown is flagged for human review and
the original OCR number is preserved verbatim.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache

from app.config import DATA_DIR
from app.schemas import Medication, ParsedDraft

DICTIONARY_PATH = DATA_DIR / "medical_dictionary.json"

FORM_PREFIX = re.compile(
    r"(?i)^\s*(?:\d+[.)]\s*)?(?P<form>tab|tabl?et|cap|capsule|syp|syrup|inj|injection|sachet|pwd|powder|drops|cream|ointment|inhaler|spray)\b[.:\-]?\s*"
)
STRENGTH = re.compile(r"(?i)\b(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|iu|%)\b")
DOSES_PER_TAKE = re.compile(r"(?i)(?:^|\s)(\d{1,2}|\d/\d)\s*(?:tablet|tab|pill|capsule|cap)s?\b")
TOKEN = re.compile(r"[A-Za-z]+(?:[-/][A-Za-z]+)*|\d+(?:\.\d+)?/?\d*|%")
DURATION = re.compile(r"(?i)\b(?:x|for|continue for)?\s*(\d+)\s*(days?|weeks?|months?|d|w|m)\b")
TIMING_PHRASES = [
    (re.compile(r"(?i)\bafter\s+(?:meals?|food|breakfast|dinner|lunch|supper)\b"), "after_food"),
    (re.compile(r"(?i)\bbefore\s+(?:meals?|food|breakfast|dinner|lunch)\b"), "before_food"),
    (re.compile(r"(?i)\bwith\s+food\b"), "after_food"),
    (re.compile(r"(?i)\bempty\s+stomach\b"), "before_food"),
]
TIMING_CODES = {"AC": "before_food", "PC": "after_food", "BB": "after_food"}
UNIT_WORDS = {"MG", "MCG", "GM", "G", "ML", "IU", "XR", "SR", "CR", "DS", "FORTE"}
FORM_CODES = {"TB", "TA", "CA", "SY"}


@lru_cache
def load_dictionary() -> dict:
    with DICTIONARY_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache
def _alias_index() -> list[tuple[str, dict]]:
    """Longest-first list of (alias, medicine entry) for fuzzy-ish matching."""
    items = [(key.lower(), value) for key, value in load_dictionary()["medicines"].items()]
    return sorted(items, key=lambda pair: len(pair[0]), reverse=True)


def _normalise(word: str) -> str:
    return re.sub(r"[^a-z0-9+/ ]", "", word.lower())


def _custom_index(custom_terms: list[dict] | None) -> list[tuple[str, dict]]:
    """This user's private aliases, checked before the global dictionary."""
    if not custom_terms:
        return []
    items: list[tuple[str, dict]] = []
    for term in custom_terms:
        alias = _normalise(term.get("term_key", ""))
        if not alias:
            continue
        display = (term.get("generic_name") or term.get("term_key") or "").strip().title()
        items.append(
            (
                alias,
                {
                    "display": display,
                    "purpose": (term.get("plain_description") or "").strip(),
                },
            )
        )
    return sorted(items, key=lambda pair: len(pair[0]), reverse=True)


def match_medicine(
    name_tokens: list[str], custom_terms: list[dict] | None = None
) -> tuple[str, dict] | None:
    joined = " ".join(name_tokens)
    normalised = _normalise(joined)
    for alias, entry in _custom_index(custom_terms) + _alias_index():
        if normalised.startswith(alias) or f" {alias} " in f" {normalised} ":
            return entry["display"], entry
    # Single-token fuzzy: known medicine is a prefix of the species name (e.g. Amlodipin)
    for token in name_tokens:
        token_n = _normalise(token)
        if len(token_n) < 4:
            continue
        for alias, entry in _alias_index():
            if alias.startswith(token_n) or token_n.startswith(alias):
                return entry["display"], entry
    return None


def parse_medication(line: str, custom_terms: list[dict] | None = None) -> Medication | None:
    dictionary = load_dictionary()
    abbrevs = dictionary["abbreviations"]
    timings_map = dictionary["timings"]
    forms = dictionary["forms"]

    raw = line.strip()
    working = raw
    form = ""
    form_match = FORM_PREFIX.match(working)
    if form_match:
        code = form_match.group("form").upper()
        form = forms.get(code, code.title())
        working = working[form_match.end():]

    strength_match = STRENGTH.search(working)
    dosage = strength_match.group(0).replace(" ", "") if strength_match else ""

    # Everything before the first abbreviation/dose marker is the drug name
    tokens = TOKEN.findall(working)
    name_tokens: list[str] = []
    for index, token in enumerate(tokens):
        upper = token.upper()
        if upper in abbrevs or STRENGTH.fullmatch(token):
            break
        # Form/strength words glue onto the drug name during OCR: "500mg" -> "Mg"
        if upper in UNIT_WORDS or upper[:2] in FORM_CODES:
            continue
        if TIMING_CODES.get(upper) and index > 0:
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z\-/+]*", token):
            name_tokens.append(token)
        if len(name_tokens) >= 4:
            break

    if not name_tokens:
        return None

    reasons: list[str] = []
    matched = match_medicine(name_tokens, custom_terms)
    if matched:
        display, entry = matched
        purpose = entry["purpose"]
        recognized = True
    else:
        display = " ".join(name_tokens).title()
        purpose = ""
        recognized = False
        reasons.append(f"Medicine '{display}' is not in the SAMAJH dictionary — needs pharmacist review.")

    freq_code = ""
    freq_info = None
    for token in tokens:
        if token.upper() in abbrevs:
            freq_code = token.upper()
            freq_info = abbrevs[freq_code]
            break

    if not freq_code:
        reasons.append("No frequency code (OD/BD/TDS/HS/SOS) could be read on this line.")

    timing_flags: list[str] = []
    timing_codes = [t.upper() for t in tokens if t.upper() in TIMING_CODES]
    timing_flags.extend(TIMING_CODES[code] for code in timing_codes)
    for pattern, flag in TIMING_PHRASES:
        if pattern.search(working):
            timing_flags.append(flag)
    # Dictionary timings (keys may be multi-word)
    for key, value in timings_map.items():
        if key.upper() in TIMING_CODES and key.upper() in [t.upper() for t in tokens]:
            continue
        if re.search(rf"(?i)\b{re.escape(key)}\b", working):
            if value.get("before_food"):
                timing_flags.append("before_food")
            if value.get("after_food"):
                timing_flags.append("after_food")

    before_food = "before_food" in timing_flags or None
    after_food = "after_food" in timing_flags or None
    if not timing_flags:
        reasons.append("Food timing (AC/PC) is missing or ambiguous.")

    duration_match = DURATION.search(working)
    duration = duration_match.group(0).strip("xX ") if duration_match else ""

    doses = DOSES_PER_TAKE.search(working)
    dose_count = doses.group(1) if doses else ""
    if dose_count:
        reasons.append(f"Verify the count of '{dose_count}' tablet(s) per dose on this line.")

    if re.search(r"(?i)\btsp\b", working):
        reasons.append("Dose written in teaspoons (tsp) — convert to an exact mL volume with the nurse.")
    elif not dosage:
        reasons.append("Dosage strength (e.g. 500mg) was not found — cannot publish safely.")

    schedule = list(freq_info["schedule"]) if freq_info else []
    meaning = freq_info["meaning"] if freq_info else ""

    return Medication(
        name=display,
        form=form,
        dosage=dosage,
        frequency_code=freq_code,
        frequency_meaning=meaning,
        timings=timing_codes,
        duration=duration,
        purpose=purpose,
        schedule=schedule,
        before_food=before_food,
        after_food=after_food,
        recognized=recognized,
        needs_review=bool(reasons),
        review_reasons=reasons,
        raw_line=raw,
    )


def needs_review(med: Medication) -> bool:
    return med.needs_review or not med.dosage or not med.frequency_code


def recompute_review(draft: ParsedDraft) -> ParsedDraft:
    """Staff-edited drafts may fix flagged fields; recompute review flags."""
    for med in draft.medications:
        reasons = [r for r in med.review_reasons if "is missing" not in r]
        if not med.dosage:
            reasons.append("Dosage strength is missing.")
        if not med.frequency_code:
            reasons.append("Frequency code is missing.")
        info = load_dictionary()["abbreviations"].get(med.frequency_code.upper())
        if info:
            med.schedule = list(info["schedule"])
            med.frequency_meaning = info["meaning"]
        else:
            med.schedule = []
            if med.frequency_code:
                reasons.append(f"Frequency code '{med.frequency_code}' is not in the dictionary.")
        med.needs_review = bool(reasons)
        med.review_reasons = reasons
    draft.review_required = any(med.needs_review for med in draft.medications) or bool(draft.unrecognized_lines)
    return draft
