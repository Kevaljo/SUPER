from __future__ import annotations

import io
import logging
import re
import shutil

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
PDF_EXTENSIONS = {".pdf"}


class OCRUnavailable(RuntimeError):
    """Raised when Tesseract cannot be reached on this machine."""


class UnsupportedFileType(ValueError):
    pass


def _configure_tesseract() -> str:
    import pytesseract

    from app.config import get_settings

    settings = get_settings()
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        return settings.tesseract_cmd

    found = shutil.which("tesseract")
    if found:
        pytesseract.pytesseract.tesseract_cmd = found
        return found

    raise OCRUnavailable(
        "Tesseract OCR executable not found. Install it (Windows: UB-Mannheim build, "
        "macOS: brew install tesseract) or set TESSERACT_CMD in backend/.env."
    )


def _preprocess(image):
    """Grayscale, denoise and adaptive-threshold a printed page for Tesseract."""
    import cv2
    import numpy as np

    arr = np.array(image.convert("RGB"))
    bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.fastNlMeansDenoising(gray, h=10)
    gray = cv2.resize(gray, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    return thresh


def _pdf_to_images(data: bytes, max_pages: int):
    import fitz
    from PIL import Image

    images = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        pages = min(doc.page_count, max_pages)
        if doc.page_count > max_pages:
            logger.warning("PDF has %s pages; only the first %s were read.", doc.page_count, max_pages)
        for index in range(pages):
            pix = doc[index].get_pixmap(dpi=300)
            images.append(Image.open(io.BytesIO(pix.tobytes("png"))))
    return images, pages


def _image_from_bytes(data: bytes):
    from PIL import Image

    return Image.open(io.BytesIO(data))


def _ocr_image(processed, pytesseract, settings) -> str:
    """OCR with the configured language set; retry Indic-only text when English finds nothing.

    English-only Tesseract on a Hindi/Gujarati page invents Latin filler, so an
    empty result on the English pass is itself the signal to switch scripts.
    """
    primary = settings.ocr_languages
    text = pytesseract.image_to_string(processed, lang=primary)
    if text.strip() or primary == settings.ocr_indian_languages:
        return text
    return pytesseract.image_to_string(processed, lang=settings.ocr_indian_languages)


def _clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _text_layer_usable(data: bytes) -> str:
    """Prefer the embedded PDF text layer when it is long enough to trust.

    The digital layer is a higher-fidelity source than OCR. Scanned PDFs carry
    (almost) no text layer, so they fall through to OpenCV + Tesseract below.
    """
    import fitz

    with fitz.open(stream=data, filetype="pdf") as doc:
        joined = "\n".join(page.get_text("text") for page in doc)
    return joined if len(re.sub(r"\s", "", joined)) >= 40 else ""


def extract_text(filename: str, data: bytes) -> tuple[str, int, list[str]]:
    """OCR a PDF or image. Returns (text, page_count, warnings)."""
    import pytesseract

    from app.config import get_settings

    settings = get_settings()
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    warnings: list[str] = []

    if ext in PDF_EXTENSIONS:
        text_layer = _text_layer_usable(data)
        images, pages = _pdf_to_images(data, settings.max_pdf_pages)
        if text_layer:
            warnings.append("PDF contained a digital text layer; it was used directly (no OCR needed).")
            ocr_text = _clean_text(text_layer)
        else:
            _configure_tesseract()
            chunks = []
            for image in images:
                processed = _preprocess(image)
                chunks.append(_ocr_image(processed, pytesseract, settings))
            ocr_text = _clean_text("\n".join(chunks))
            warnings.append("Scanned PDF: OpenCV preprocessing + Tesseract OCR applied per page.")
    elif ext in IMAGE_EXTENSIONS:
        _configure_tesseract()
        image = _image_from_bytes(data)
        processed = _preprocess(image)
        ocr_text = _clean_text(_ocr_image(processed, pytesseract, settings))
        pages = 1
        warnings.append("Image upload: OpenCV preprocessing + Tesseract OCR applied.")
    else:
        raise UnsupportedFileType(f"Unsupported file type '{ext}'. Upload a PDF, PNG or JPG.")

    if not ocr_text:
        warnings.append("No readable text was detected. Try a clearer scan of a printed summary.")
    return ocr_text, pages, warnings
