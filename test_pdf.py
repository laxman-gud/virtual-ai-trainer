
from pathlib import Path

from pdf_processor import process_pdf


PROJECT_ROOT = Path(__file__).resolve().parent

PDF_DIR = PROJECT_ROOT / "uploads"
OUTPUT_DIR = PROJECT_ROOT / "processed"

# Put your test PDF in uploads/ and use its filename here.
PDF_FILE = PDF_DIR / "sample.pdf"

OUTPUT_FILE = OUTPUT_DIR / "sample.pdf.json"


print("Starting PDF processing...")

document = process_pdf(
    pdf_path=PDF_FILE,
    output_path=OUTPUT_FILE,
    original_filename=PDF_FILE.name,
    language="eng"
)

print("\nPDF processing successful!")

print("Summary:")
print(document["summary"])

print("\nExtracted page content:")

for page in document["cells"]:
    print(f"\nPage {page['page_number']}")
    print("Method:", page["extraction_method"])
    print("OCR used:", page["ocr_used"])
    print("Text:")
    print(page["source"][:500])

print("\nJSON saved at:")
print(OUTPUT_FILE)
