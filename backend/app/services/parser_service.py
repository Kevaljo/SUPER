from __future__ import annotations

import re

from app.schemas import Medication, ParsedDraft, Section

# --- PII patterns (DPDPA 2023: redact before any further processing) ---------
PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "email",
        re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "phone",
        re.compile(r"(?<!\d)(?:\+91[\s-]?)?(?:0)?\d{5}[\s-]?\d{5}(?!\d)"),
        "[REDACTED_PHONE]",
    ),
    (
        "aadhaar",
        re.compile(r"(?<!\d)\d{4}\s?\d{4}\s?\d{4}(?!\d)"),
        "[REDACTED_ID]",
    ),
    (
        "patient_id",
        re.compile(r"\b(?:IPD|OPD|MRN|UHID|ADM(?:ISSION)?\s*(?:NO|ID|NUMBER)?)\b[\s:#.-]*[A-Z0-9/-]{4,}", re.IGNORECASE),
        "[REDACTED_ID]",
    ),
    (
        "name",
        re.compile(
            r"\b(?:Patient\s*(?:Name|:)|Name\s*(?:of\s*(?:the\s*)?Patient|:)|Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?)\s*[:.]?\s*"
            r"([A-Z][a-zA-Z]+(?:\.?)(?:\s+[A-Z][a-zA-Z]+(?:\.?)){0,4})"
        ),
        "[REDACTED_NAME]",
    ),
    (
        "age_sex",
        re.compile(r"\b(?:Age|Sex|Gender)\s*[:./]\s*[0-9A-Za-z/ ]{1,18}", re.IGNORECASE),
        "[REDACTED_DEMOGRAPHIC]",
    ),
    (
        "address",
        re.compile(
            r"(?:\bAddress\b|\bResidence\b)\s*[:.]?\s*(.+?)(?=\n|$)",
            re.IGNORECASE,
        ),
        "[REDACTED_ADDRESS]",
    ),
]

SUSPICIOUS_LINE = re.compile(
    r"(?i)\b(?:redacted|patient id|uhid|ipd|opd no|mrn|phone|mobile|address|aadhaar|email)\b"
)
PII_REPLACEMENTS = {label: replacement for label, _, replacement in PII_PATTERNS}

# --- Segmentation cues --------------------------------------------------------
MEDICATION_START = re.compile(
    r"(?i)^\s*(?:\d+[.)]\s*)?(?:tab|tabl?et|cap|capsule|syp|syrup|inj|injection|sachet|pwd|drops|cream|oint)\b[.:\-]?\s*"
)
MEDICATION_INLINE = re.compile(
    r"(?i)\b(?:tab|tabl?et|cap|capsule|syp|syrup|inj|injection|sachet|pwd)\b[.:\-]?\s*([A-Za-z][A-Za-z0-9+\-/]*)"
)
MEDICATION_SPLIT = re.compile(r"(?i)\s*,\s*(?=\b(?:tab|cap|syp|inj|tablet|capsule|syrup)\b[.:\-]?)")

PRECAUTION_CUES = re.compile(
    r"(?i)\b(?:avoid|do not|don't|don t|no heavy|lifestyle|diet|rest|exercise|walk|alcohol|smok|strenuous|precaution|advice|advisory|drink|water|liquid|wound|bandage|dressing|suture|stitches|instruct)\b"
)
FOLLOW_UP_CUES = re.compile(
    r"(?i)\b(?:follow[\s-]?up|review|revisit|re-visit|come back|next visit|opd|report (?:back|to)|after \d+ (?:days?|weeks?)|in \d+ (?:days?|weeks?))\b"
)
HEADING = re.compile(
    r"(?i)^\s*(?:advice|advise|instructions?|precautions?|lifestyle|follow[\s-]?up|review|medications?|medicines?|drugs?|discharge)\s*[:\-]?\s*$"
)

DURATION = re.compile(r"(?i)\b(?:x|for|continue for)?\s*(\d+)\s*(days?|weeks?|months?|d|w|m)\b")


def redact_pii(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    output = text
    for label, pattern, replacement in PII_PATTERNS:
        if pattern.groups:
            # The name pattern captures the value in group 1; substituting the
            # whole match would drop the "Name:" label and keep the patient's name.
            # Replace only the span of group 1 so the surrounding line survives.
            spans = [m.span(1) for m in pattern.finditer(output)]
            for start, end in reversed(spans):
                output = output[:start] + replacement + output[end:]
            if spans:
                counts[label] = counts.get(label, 0) + len(spans)
            continue
        output, n = pattern.subn(replacement, output)
        if n:
            counts[label] = counts.get(label, 0) + n
    return output, counts


def _normalise_lines(text: str) -> list[str]:
    lines = []
    for raw in text.split("\n"):
        line = raw.strip(" \t-•*")
        if line and not HEADING.match(line):
            lines.append(line)
    return lines


def _split_medication_text(text: str) -> list[str]:
    return [part.strip() for part in MEDICATION_SPLIT.split(text) if part.strip()]


def segment(text: str, parse_medication) -> ParsedDraft:
    """Split anonymized OCR text into medications, precautions and follow-up.

    `parse_medication` is injected from the simplifier so segmentation stays
    free of dictionary knowledge.
    """
    lines = _normalise_lines(text)
    medications: list[Medication] = []
    precautions: list[str] = []
    follow_up: list[str] = []
    unrecognized: list[str] = []

    for line in lines:
        handled = False
        for chunk in _split_medication_text(line):
            if MEDICATION_START.match(chunk):
                med = parse_medication(chunk)
                if med is not None and med.name:
                    medications.append(med)
                    handled = True
        if not handled and MEDICATION_START.match(line):
            med = parse_medication(line)
            if med is not None and med.name:
                medications.append(med)
                handled = True
        if handled:
            continue

        if SUSPICIOUS_LINE.search(line):
            unrecognized.append(line)
            continue

        # Inline "Tab. X ... Tab. Y" inside one sentence
        inline = list(MEDICATION_INLINE.finditer(line))
        if inline:
            for match in inline:
                med = parse_medication(line[match.start():])
                if med and med.name:
                    medications.append(med)
            continue

        if FOLLOW_UP_CUES.search(line):
            follow_up.append(line)
        elif PRECAUTION_CUES.search(line):
            precautions.append(line)
        elif MEDICATION_START.match(line):
            unrecognized.append(line)
        elif len(line.split()) >= 3:
            precautions.append(line)

    if not medications:
        for match in MEDICATION_INLINE.finditer(text):
            med = parse_medication(text[match.start():])
            if med and med.name:
                medications.append(med)

    review_required = any(med.needs_review for med in medications) or bool(unrecognized)
    return ParsedDraft(
        medications=medications,
        lifestyle_and_precautions=Section(
            text=" ".join(precautions), items=precautions
        ),
        follow_up=Section(text=" ".join(follow_up), items=follow_up),
        unrecognized_lines=unrecognized,
        review_required=review_required,
    )
