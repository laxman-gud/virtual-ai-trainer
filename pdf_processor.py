
import json
import shutil
from pathlib import Path

import fitz
import pytesseract
from PIL import Image


# --------------------------------------------------
# TESSERACT CONFIGURATION
# --------------------------------------------------

DEFAULT_TESSERACT_PATH = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def configure_tesseract():
    """Locate and configure the Tesseract executable."""

    executable = shutil.which("tesseract")

    if executable:
        pytesseract.pytesseract.tesseract_cmd = executable

    elif Path(DEFAULT_TESSERACT_PATH).exists():
        pytesseract.pytesseract.tesseract_cmd = (
            DEFAULT_TESSERACT_PATH
        )

    else:
        raise FileNotFoundError(
            "Tesseract OCR was not found. "
            "Install Tesseract and add it to Windows PATH."
        )


# --------------------------------------------------
# OCR FUNCTIONS
# --------------------------------------------------

def perform_ocr(image, language="eng"):
    """Extract text from a PIL image using Tesseract."""

    configure_tesseract()

    text = pytesseract.image_to_string(
        image,
        lang=language,
        config="--oem 3 --psm 3"
    )

    return text.strip()


def extract_page_text(page, language="eng"):
    """
    Extract text from a PDF page.

    Use native extraction when meaningful text exists.
    Use OCR when the page is scanned or contains very
    little selectable text.
    """

    native_text = page.get_text("text").strip()

    image_count = len(page.get_images(full=True))

    # Determine whether OCR is required.
    needs_ocr = (
        len(native_text) < 80
        or (image_count > 0 and len(native_text) < 150)
    )

    if not needs_ocr:
        return {
            "text": native_text,
            "extraction_method": "native_text",
            "ocr_used": False,
            "image_count": image_count
        }

    # Render PDF page at 300 DPI.
    pixmap = page.get_pixmap(
        matrix=fitz.Matrix(300 / 72, 300 / 72),
        alpha=False
    )

    image = Image.frombytes(
        "RGB",
        [pixmap.width, pixmap.height],
        pixmap.samples
    )

    ocr_text = perform_ocr(
        image,
        language=language
    )

    # Use OCR output if it contains more useful text.
    if len(ocr_text) > len(native_text):
        final_text = ocr_text
        extraction_method = "ocr"
    else:
        final_text = native_text
        extraction_method = (
            "native_text_with_ocr_check"
        )

    return {
        "text": final_text.strip(),
        "extraction_method": extraction_method,
        "ocr_used": True,
        "image_count": image_count
    }


# --------------------------------------------------
# PDF EXTRACTION
# --------------------------------------------------

def extract_pdf(
    pdf_path,
    original_filename=None,
    language="eng"
):
    """Extract text and OCR content from a PDF."""

    pdf_path = Path(pdf_path)

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF not found: {pdf_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(
            "Only PDF files are supported."
        )

    pages = []

    total_ocr_pages = 0
    total_image_pages = 0
    total_words = 0

    with fitz.open(str(pdf_path)) as pdf:

        if pdf.is_encrypted:
            raise ValueError(
                "This PDF is encrypted or password protected."
            )

        total_pages = len(pdf)

        if total_pages == 0:
            raise ValueError("The PDF contains no pages.")

        for page_index, page in enumerate(pdf):

            result = extract_page_text(
                page,
                language=language
            )

            text = result["text"]

            word_count = len(text.split())
            total_words += word_count

            if result["ocr_used"]:
                total_ocr_pages += 1

            if result["image_count"] > 0:
                total_image_pages += 1

            page_result = {
                "page_number": page_index + 1,
                "cell_number": page_index + 1,
                "cell_type": "markdown",
                "source": text,
                "extraction_method": result[
                    "extraction_method"
                ],
                "ocr_used": result["ocr_used"],
                "image_count": result["image_count"],
                "word_count": word_count
            }

            pages.append(page_result)

    document = {
        "document_type": "pdf_document",
        "source_file": (
            original_filename or pdf_path.name
        ),
        "summary": {
            "total_pages": len(pages),
            "ocr_pages": total_ocr_pages,
            "pages_with_images": total_image_pages,
            "total_words": total_words
        },
        "cells": pages,
        "processing_notes": [
            "Original PDF page order is preserved.",
            "Selectable text is extracted directly.",
            "Scanned pages are processed using Tesseract OCR.",
            "OCR language: " + language,
            "PDF pages are not modified.",
            "Images are processed as part of page rendering."
        ]
    }

    return document


# --------------------------------------------------
# SAVE STRUCTURED JSON
# --------------------------------------------------

def process_pdf(
    pdf_path,
    output_path,
    original_filename=None,
    language="eng"
):
    """Extract PDF content and save it as structured JSON."""

    document = extract_pdf(
        pdf_path=pdf_path,
        original_filename=original_filename,
        language=language
    )

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            document,
            file,
            indent=4,
            ensure_ascii=False
        )

    return document
