from __future__ import annotations

import logging
import os
from pathlib import Path

from app.config import DATA_DIR

logger = logging.getLogger(__name__)

FONT_DIR = DATA_DIR / "fonts"
FONT_CANDIDATES = {
    "hi": ("NotoSansDevanagari-Regular.ttf",),
    "gu": ("NotoSansGujarati-Regular.ttf",),
    "en": ("NotoSans-Regular.ttf",),
}
OS_FONT_CANDIDATES = {
    "hi": ("Nirmala.ttf", "NotoSansDevanagari-Regular.ttf"),
    "gu": ("Shruti.ttf", "NotoSansGujarati-Regular.ttf"),
    "en": ("segoeui.ttf", "arial.ttf"),
}

PAGE_W, PAGE_H = 595, 842
MARGIN = 50
INK = (0.06, 0.09, 0.16)
TEAL = (0.06, 0.46, 0.43)
AMBER = (0.85, 0.47, 0.02)


def _font_path(lang: str) -> Path | None:
    # Only supported languages resolve; an unknown one must not borrow the
    # English face and quietly render missing glyphs.
    if lang not in FONT_CANDIDATES:
        return None
    for name in FONT_CANDIDATES[lang]:
        candidate = FONT_DIR / name
        if candidate.exists():
            return candidate
    font_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for name in OS_FONT_CANDIDATES[lang]:
        candidate = font_dir / name
        if candidate.exists():
            return candidate
    return None


def build_guide_pdf(
    guide_id: str,
    block: dict,
    safety_notice: str,
    hospital_name: str = "",
    target_dir: Path | None = None,
) -> Path:
    """Render the patient guide in its own regional script on an A4 page.

    Uses TextWriter rather than page.insert_text: insert_text does not shape or
    fall back across scripts and emits missing-glyph bytes for Indic text, while
    TextWriter shapes Devanagari/Gujarati correctly and carries Latin drug names
    through the same face.
    """
    import fitz

    lang = block.get("language", "en")
    font_path = _font_path(lang)
    if font_path is None:
        expected = ", ".join(FONT_CANDIDATES.get(lang, ())) or f"unsupported language '{lang}'"
        raise RuntimeError(f"No {lang} font available for the PDF. Expected {expected} in {FONT_DIR}.")
    body = fitz.Font(fontfile=str(font_path))

    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    width = PAGE_W - 2 * MARGIN
    y = MARGIN + 10

    def wrap(text: str, size: float) -> list[str]:
        lines: list[str] = []
        current = ""
        for word in text.split(" "):
            trial = f"{current} {word}".strip()
            if body.text_length(trial, fontsize=size) > width and current:
                lines.append(current)
                current = word
            else:
                current = trial
        if current:
            lines.append(current)
        return lines

    def new_page() -> None:
        nonlocal page, y
        page = doc.new_page(width=PAGE_W, height=PAGE_H)
        y = MARGIN

    def draw(text: str, size: float, color=INK, gap: float = 6) -> None:
        nonlocal y
        if not text:
            y += gap
            return
        for line in wrap(text, size):
            if y + size > PAGE_H - MARGIN:
                new_page()
            tw = fitz.TextWriter(page.rect, color=color)
            tw.append((MARGIN, y + size), line, font=body, fontsize=size)
            tw.write_text(page)
            y += size * 1.55
        y += gap

    draw("SAMAJH", 9, TEAL, gap=2)
    if hospital_name:
        draw(hospital_name, 10, INK, gap=2)
    draw(block.get("greeting", ""), 18, INK, gap=14)

    for med in block.get("medicines", []):
        draw(f"{med['name']} {med['dosage']}", 14, TEAL, gap=2)
        draw(med.get("schedule_text", ""), 12, gap=2)
        if med.get("purpose"):
            draw(med["purpose"], 10, gap=8)
        y += 8

    draw(block.get("precautions_title", ""), 14, TEAL, gap=4)
    for item in block.get("precautions", []):
        draw(f"\u2022 {item}", 12, gap=2)

    y += 6
    draw(block.get("follow_up_title", ""), 14, TEAL, gap=4)
    for item in block.get("follow_up", []):
        draw(f"\u2022 {item}", 12, gap=2)

    y += 10
    draw(safety_notice, 9, AMBER, gap=0)

    target = (target_dir or (DATA_DIR.parent / "runtime")) / f"{guide_id}-{lang}.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(target))
    doc.close()
    return target
