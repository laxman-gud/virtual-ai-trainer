
import json
from pathlib import Path
from html.parser import HTMLParser

import fitz
import nbformat


# --------------------------------------------------
# HTML TEXT EXTRACTION
# --------------------------------------------------

class HTMLTextExtractor(HTMLParser):

    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.skip_content = False

    def handle_starttag(self, tag, attrs):
        if tag.lower() in ["script", "style"]:
            self.skip_content = True

    def handle_endtag(self, tag):
        if tag.lower() in ["script", "style"]:
            self.skip_content = False

    def handle_data(self, data):
        if not self.skip_content:
            cleaned = data.strip()
            if cleaned:
                self.text_parts.append(cleaned)

    def get_text(self):
        return "\n".join(self.text_parts)


# --------------------------------------------------
# COMMON HELPERS
# --------------------------------------------------

def extract_source(source):

    if isinstance(source, list):
        return "".join(source)

    return str(source or "")


# --------------------------------------------------
# NOTEBOOK OUTPUT EXTRACTION
# --------------------------------------------------

def extract_output(output):

    output_type = output.get("output_type", "unknown")

    result = {
        "output_type": output_type,
        "text": "",
        "mime_type": None,
        "available_mime_types": [],
        "has_image": False,
        "error_name": None,
        "error_value": None
    }

    if output_type == "stream":

        result["text"] = extract_source(
            output.get("text", "")
        )

        result["name"] = output.get("name")

        return result

    if output_type == "error":

        result["error_name"] = output.get("ename")
        result["error_value"] = output.get("evalue")

        traceback = output.get("traceback", [])

        result["text"] = "\n".join(traceback)

        return result

    data = output.get("data", {})

    if not data:
        return result

    result["available_mime_types"] = list(data.keys())

    result["has_image"] = any(
        mime_type.startswith("image/")
        for mime_type in data.keys()
    )

    preferred_types = [
        "text/plain",
        "text/markdown",
        "text/html"
    ]

    for mime_type in preferred_types:

        if mime_type in data:

            content = data[mime_type]

            result["mime_type"] = mime_type

            if mime_type == "text/html":

                parser = HTMLTextExtractor()

                parser.feed(
                    extract_source(content)
                )

                result["text"] = parser.get_text()

            else:

                result["text"] = extract_source(content)

            break

    if not result["text"] and result["has_image"]:

        result["text"] = (
            "[Visual output detected. "
            "Image data is not extracted.]"
        )

    return result


# --------------------------------------------------
# NOTEBOOK CELL EXTRACTION
# --------------------------------------------------

def extract_cell(cell, cell_number):

    cell_type = cell.get("cell_type", "unknown")

    source = extract_source(
        cell.get("source", "")
    )

    cell_result = {
        "cell_number": cell_number,
        "cell_id": cell.get("id"),
        "cell_type": cell_type,
        "source": source,
        "execution_count": cell.get("execution_count"),
        "metadata": dict(cell.get("metadata", {})),
        "outputs": [],
        "attachment_names": []
    }

    if cell_type == "markdown":

        attachments = cell.get("attachments", {})

        cell_result["attachment_names"] = list(
            attachments.keys()
        )

    if cell_type == "code":

        outputs = cell.get("outputs", [])

        cell_result["outputs"] = [
            extract_output(output)
            for output in outputs
        ]

    return cell_result


# --------------------------------------------------
# JUPYTER NOTEBOOK PROCESSOR
# --------------------------------------------------

def extract_notebook(notebook_path, original_filename=None):

    notebook_path = Path(notebook_path)

    if not notebook_path.exists():

        raise FileNotFoundError(
            f"Notebook not found: {notebook_path}"
        )

    if notebook_path.suffix.lower() != ".ipynb":

        raise ValueError(
            "Only .ipynb files are supported by this processor."
        )

    notebook = nbformat.read(
        str(notebook_path),
        as_version=4
    )

    nbformat.validate(notebook)

    metadata = dict(notebook.metadata)

    kernelspec = metadata.get("kernelspec", {})

    language_info = metadata.get("language_info", {})

    cells = []

    for index, cell in enumerate(
        notebook.cells,
        start=1
    ):

        cells.append(
            extract_cell(cell, index)
        )

    markdown_count = sum(
        1 for cell in cells
        if cell["cell_type"] == "markdown"
    )

    code_count = sum(
        1 for cell in cells
        if cell["cell_type"] == "code"
    )

    output_count = sum(
        len(cell["outputs"])
        for cell in cells
    )

    error_count = sum(
        1
        for cell in cells
        for output in cell["outputs"]
        if output["output_type"] == "error"
    )

    image_count = sum(
        1
        for cell in cells
        for output in cell["outputs"]
        if output["has_image"]
    )

    document = {

        "document_type": "jupyter_notebook",

        "source_file": (
            original_filename or notebook_path.name
        ),

        "notebook_metadata": metadata,

        "notebook_format": {
            "major": notebook.nbformat,
            "minor": notebook.nbformat_minor
        },

        "environment": {
            "kernel_name": kernelspec.get("name"),
            "kernel_display_name": kernelspec.get("display_name"),
            "programming_language": language_info.get("name"),
            "language_version": language_info.get("version")
        },

        "summary": {
            "total_cells": len(cells),
            "markdown_cells": markdown_count,
            "code_cells": code_count,
            "total_outputs": output_count,
            "error_outputs": error_count,
            "image_outputs": image_count
        },

        "cells": cells,

        "processing_notes": [
            "Original notebook cell order is preserved.",
            "Code cells are extracted but never executed.",
            "Text outputs are extracted where available.",
            "Image data is detected but not stored.",
            "Notebook attachments are identified by name."
        ]
    }

    return document


# --------------------------------------------------
# PDF PROCESSOR
# --------------------------------------------------

def extract_pdf(pdf_path, original_filename=None):

    pdf_path = Path(pdf_path)

    if not pdf_path.exists():

        raise FileNotFoundError(
            f"PDF not found: {pdf_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":

        raise ValueError(
            "Only PDF files are supported by this processor."
        )

    pages = []

    try:

        with fitz.open(str(pdf_path)) as pdf:

            if pdf.is_encrypted:

                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            total_pages = len(pdf)

            for page_index, page in enumerate(
                pdf,
                start=1
            ):

                page_text = page.get_text("text")

                pages.append({

                    "page_number": page_index,

                    "text": page_text.strip(),

                    "has_text": bool(page_text.strip())

                })

    except fitz.FileDataError as error:

        raise ValueError(
            f"Unable to read PDF file: {error}"
        ) from error

    extracted_pages = sum(
        1 for page in pages
        if page["has_text"]
    )

    total_words = sum(
        len(page["text"].split())
        for page in pages
    )

    document = {

        "document_type": "pdf_document",

        "source_file": (
            original_filename or pdf_path.name
        ),

        "summary": {

            "total_pages": total_pages,

            "pages_with_text": extracted_pages,

            "empty_pages": total_pages - extracted_pages,

            "total_words": total_words

        },

        "pages": pages,

        "processing_notes": [

            "PDF text is extracted page by page.",

            "Original page order is preserved.",

            "Scanned image pages require OCR.",

            "PDF images are not extracted in this stage."

        ]

    }

    return document


# --------------------------------------------------
# SAVE STRUCTURED DOCUMENT
# --------------------------------------------------

def save_document(document, output_path):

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
            ensure_ascii=False,
            default=str
        )

    return document


# --------------------------------------------------
# PROCESS NOTEBOOK
# --------------------------------------------------

def process_notebook(
    notebook_path,
    output_path,
    original_filename=None
):

    document = extract_notebook(
        notebook_path,
        original_filename
    )

    return save_document(
        document,
        output_path
    )


# --------------------------------------------------
# PROCESS PDF
# --------------------------------------------------

def process_pdf(
    pdf_path,
    output_path,
    original_filename=None
):

    document = extract_pdf(
        pdf_path,
        original_filename
    )

    return save_document(
        document,
        output_path
    )


# --------------------------------------------------
# GENERIC DOCUMENT PROCESSOR
# --------------------------------------------------

def process_document(
    file_path,
    output_path,
    original_filename=None
):

    file_path = Path(file_path)

    extension = file_path.suffix.lower()

    if extension == ".ipynb":

        return process_notebook(
            file_path,
            output_path,
            original_filename
        )

    elif extension == ".pdf":

        return process_pdf(
            file_path,
            output_path,
            original_filename
        )

    else:

        raise ValueError(
            f"Unsupported file format: {extension}"
        )
