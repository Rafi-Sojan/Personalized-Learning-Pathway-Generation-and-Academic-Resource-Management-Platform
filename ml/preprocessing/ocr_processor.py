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

            if len(text) > remaining:
                raise ValueError("OCR text exceeds the configured character limit")
            results[page_number] = text
            remaining -= len(text)

    return results
