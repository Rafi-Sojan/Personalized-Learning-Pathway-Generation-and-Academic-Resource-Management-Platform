from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import fitz


_SOURCE_WORDS = frozenset({
    "the", "and", "for", "from", "with", "each", "that", "which", "using",
    "course", "semester", "question", "part", "marks", "unit", "module",
    "explain", "define", "discuss", "describe", "calculate", "draw", "find",
})


def _recover_photo_text(page: fitz.Page) -> str:
    """Retry an empty photographed page with two bounded text-segmentation modes."""
    import fitz
    from PIL import Image, ImageOps
    import pytesseract

    images = page.get_image_info()
    if not images:
        return ""
    clip = page.rect
    if len(images) == 1:
        photo = clip & fitz.Rect(images[0]["bbox"])
        if photo.get_area() >= clip.get_area() * 0.3:
            clip = photo
    scale = min(3.0, 2300 / max(clip.width, clip.height))
    pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip, colorspace=fitz.csGRAY, alpha=False)
    image = ImageOps.autocontrast(Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples), cutoff=1)
    for segmentation in (6, 11):
        try:
            text = normalize_ocr_text(pytesseract.image_to_string(image, config=f"--psm {segmentation}", timeout=6))
        except RuntimeError:
            continue
        words = re.findall(r"\b[a-z]{3,}\b", text.casefold())
        # Reject stray letters recognized on blank, illustrated, or severely blurred pages.
        if len(words) >= 20 and len(_SOURCE_WORDS.intersection(words)) >= 4:
            return text
    return ""


def normalize_ocr_text(text: str) -> str:
    """Normalize OCR spacing while retaining line boundaries for syllabus parsing."""
    lines = (" ".join(line.split()) for line in text.replace("\u00ad", "").splitlines())
    return "\n".join(line for line in lines if line)


def run_pdf_ocr(path: str, max_chars: int) -> str:
    """OCR pages from a PDF, rejecting rather than silently truncating oversized output."""
    if max_chars < 1:
        raise ValueError("maximum OCR text length must be positive")
    try:
        import fitz  # type: ignore[import-untyped]
        import pytesseract  # type: ignore[import-not-found,import-untyped]
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("OCR dependencies are missing") from exc
    document = fitz.open(path)
    try:
        chunks: list[str] = []
        total = 0
        for page_number, page in enumerate(document, start=1):
            pixmap = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            text = normalize_ocr_text(pytesseract.image_to_string(image))
            marker = f"[[PAGE {page_number}]]\n"
            separator_length = 1 if chunks else 0
            required = separator_length + len(marker) + len(text)
            if total + required > max_chars:
                raise ValueError("OCR text exceeds the configured character limit")
            chunks.append(f"{marker}{text}")
            total += required
        return "\n".join(chunks)
    finally:
        document.close()


def run_pdf_ocr_pages(
    path: str,
    page_numbers: list[int],
    max_chars: int,
) -> dict[int, str]:
    """OCR selected PDF pages using original 1-based page numbers."""

    if max_chars < 1:
        raise ValueError("maximum OCR text length must be positive")
    if not page_numbers:
        return {}

    try:
        import fitz
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "OCR dependencies are missing"
        ) from exc

    results: dict[int, str] = {}
    remaining = max_chars

    with fitz.open(path) as document:
        for page_number in sorted(set(page_numbers)):
            if not 1 <= page_number <= len(document):
                raise ValueError("Invalid OCR page number")

            if remaining <= 0:
                raise ValueError("OCR text exceeds the configured character limit")

            page = document[page_number - 1]

            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(1.5, 1.5),
                alpha=False,
            )

            image = Image.frombytes(
                "RGB",
                (pixmap.width, pixmap.height),
                pixmap.samples,
            )

            text = normalize_ocr_text(
                pytesseract.image_to_string(image)
            )
            if not text:
                text = _recover_photo_text(page)

            if len(text) > remaining:
                raise ValueError("OCR text exceeds the configured character limit")
            results[page_number] = text
            remaining -= len(text)

    return results
