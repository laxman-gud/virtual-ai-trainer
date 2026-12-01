
import html
import json
import re
import uuid
from html.parser import HTMLParser
from pathlib import Path

import streamlit as st

from document_processor import process_document
from voice_generator import generate_audio, get_available_voices
from pdf_processor import process_pdf


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_DIR = BASE_DIR / "uploads"
PROCESSED_DIR = BASE_DIR / "processed"
AUDIO_DIR = BASE_DIR / "generated_audio"

for folder in [UPLOAD_DIR, PROCESSED_DIR, AUDIO_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# STREAMLIT CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Virtual AI Trainer",
    page_icon="🎓",
    layout="wide"
)


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "uploaded_files" not in st.session_state:
    st.session_state["uploaded_files"] = []

if "processed_notebooks" not in st.session_state:
    st.session_state["processed_notebooks"] = {}

# Restore processed notebook information after a page refresh.
processed_json_files = (
    list(PROCESSED_DIR.glob("*.ipynb.json"))
    + list(PROCESSED_DIR.glob("*.pdf.json"))
)
for json_file in processed_json_files:
    stored_name = json_file.name[:-5]

    if stored_name not in st.session_state["processed_notebooks"]:
        try:
            with open(json_file, "r", encoding="utf-8") as file:
                document = json.load(file)

            st.session_state["processed_notebooks"][stored_name] = {
                "document": document,
                "output_path": str(json_file)
            }
        except (OSError, json.JSONDecodeError):
            pass


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def get_uploaded_documents():
    """Return uploaded notebooks and PDFs that exist on disk."""

    documents = []

    for item in st.session_state["uploaded_files"]:

        extension = Path(
            item["original_name"]
        ).suffix.lower()

        if extension not in [".ipynb", ".pdf"]:
            continue

        source_path = UPLOAD_DIR / item["stored_name"]

        if source_path.exists():
            documents.append(item)

    return documents

def display_notebook_summary(document):
    """Display notebook processing statistics."""

    summary = document.get("summary", {})

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Cells",
        summary.get("total_cells", 0)
    )

    col2.metric(
        "Markdown Cells",
        summary.get("markdown_cells", 0)
    )

    col3.metric(
        "Code Cells",
        summary.get("code_cells", 0)
    )

    col4.metric(
        "Text/Image Outputs",
        summary.get("total_outputs", 0)
    )


class PlainTextExtractor(HTMLParser):
    """Extract readable text from HTML."""

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        cleaned = data.strip()
        if cleaned:
            self.parts.append(cleaned)

    def get_text(self):
        return " ".join(self.parts)




def clean_markdown(text):
    """Prepare readable text with natural sentence pauses."""

    if not text:
        return ""

    text = str(text)

    # Remove fenced code blocks.
    text = re.sub(
        r"```.*?```",
        " ",
        text,
        flags=re.DOTALL
    )

    # Remove Markdown images.
    text = re.sub(r"!\[.*?\]\(.*?\)", " ", text)

    # Keep link text but remove URLs.
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)

    # Remove HTML tags.
    parser = PlainTextExtractor()

    try:
        parser.feed(text)
        text = "\n".join(parser.parts)
    except Exception:
        pass

    # Remove Markdown formatting.
    text = re.sub(r"#{1,6}\s*", "", text)
    text = re.sub(r"(\*\*|__)(.*?)\1", r"\2", text)
    text = re.sub(r"(\*|_)(.*?)\1", r"\2", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # Remove Markdown list and quote markers.
    text = re.sub(
        r"^\s*[-*+>]\s*",
        "",
        text,
        flags=re.MULTILINE
    )

    # Convert dashes into natural pauses.
    text = re.sub(r"[–—-]", ", ", text)

    # Remove unwanted special characters.
    # Keep commas, full stops, question marks and exclamation marks.
    text = re.sub(
        r"""[;:'"“”‘’()\[\]{}_/\\|@#$%^&*+=~<>]""",
        " ",
        text
    )

    # Normalize spaces within each line.
    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in text.splitlines()
    ]

    # Preserve paragraph boundaries.
    text = "\n\n".join(
        line for line in lines if line
    )

    return html.unescape(text).strip()



def build_narration_text(document):
    """
    Prepare narration from either a Jupyter Notebook
    or a PDF document.
    """

    narration_parts = []

    document_type = document.get("document_type", "")

    # Support both document formats.
    cells = document.get("cells", [])

    if not cells:
        cells = document.get("pages", [])

    for cell in cells:

        cell_type = cell.get("cell_type", "markdown")

        # PDF pages and notebook Markdown cells.
        if cell_type == "markdown":

            source_text = cell.get(
                "source",
                cell.get("text", "")
            )

            cleaned_text = clean_markdown(source_text)

            if cleaned_text:
                narration_parts.append(cleaned_text)

        # Notebook code-cell outputs.
        elif cell_type == "code":

            for output in cell.get("outputs", []):

                if output.get("output_type") == "error":
                    continue

                output_text = clean_markdown(
                    output.get("text", "")
                )

                if output_text:
                    narration_parts.append(output_text)

    # Fallback for PDF structures containing a single text field.
    if not narration_parts and document_type == "pdf_document":

        direct_text = document.get("text", "")

        if direct_text:
            cleaned_text = clean_markdown(direct_text)

            if cleaned_text:
                narration_parts.append(cleaned_text)

    return "\n\n".join(narration_parts).strip()

# --------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------

st.sidebar.title("🎓 Virtual AI Trainer")

page = st.sidebar.radio(
    "Navigation",
    [
        "Home",
        "Upload Learning Material",
        "Notebook Processing",
        "PDF Processing",
        "Voice Output",
        "Training Configuration",
        "My Training Sessions"
    ]
)

st.sidebar.divider()
st.sidebar.caption("Local AI Training Application")


# --------------------------------------------------
# HOME PAGE
# --------------------------------------------------

if page == "Home":

    st.title("🎓 Virtual AI Trainer")

    st.write(
        "Convert your learning materials into structured "
        "training content and spoken lessons."
    )

    st.subheader("Current Capabilities")

    col1, col2, col3 = st.columns(3)

    col1.info(
        "**Stage 1**\n\n"
        "Application setup and file upload."
    )

    col2.success(
        "**Stage 2**\n\n"
        "Jupyter Notebook extraction and processing."
    )

    col3.success(
        "**Stage 3A / 3B**\n\n"
        "Local voice generation and audio playback."
    )

    st.write("### Getting Started")

    st.write(
        "1. Upload a Jupyter Notebook.\n"
        "2. Process the notebook.\n"
        "3. Open Voice Output.\n"
        "4. Generate and listen to the narration."
    )


# --------------------------------------------------
# UPLOAD LEARNING MATERIAL
# --------------------------------------------------

elif page == "Upload Learning Material":

    st.title("📁 Upload Learning Material")

    st.write(
        "Upload your learning materials. "
        "Notebook processing is currently supported."
    )

    uploaded_file = st.file_uploader(
        "Choose a learning material",
        type=[
            "ipynb",
            "pdf"
        ]
    )

    if uploaded_file is not None:

        st.write("**Selected file:**", uploaded_file.name)

        if st.button("Upload File", type="primary"):

            unique_name = (
                f"{uuid.uuid4().hex}_"
                f"{Path(uploaded_file.name).name}"
            )

            destination = UPLOAD_DIR / unique_name

            with open(destination, "wb") as file:
                file.write(uploaded_file.getbuffer())

            file_info = {
                "original_name": uploaded_file.name,
                "stored_name": unique_name,
                "size": uploaded_file.size
            }

            existing_names = [
                item["stored_name"]
                for item in st.session_state["uploaded_files"]
            ]

            if unique_name not in existing_names:
                st.session_state["uploaded_files"].append(
                    file_info
                )

            st.success("File uploaded successfully!")

    st.divider()

    st.subheader("Uploaded Files")

    if st.session_state["uploaded_files"]:

        for item in st.session_state["uploaded_files"]:

            st.write(
                f"📄 {item['original_name']} "
                f"({item['size'] / 1024:.1f} KB)"
            )

    else:
        st.info("No files uploaded yet.")

# --------------------------------------------------
# NOTEBOOK PROCESSING
# --------------------------------------------------

elif page == "Notebook Processing":

    st.title("📚 Notebook Processing")

    st.write(
        "Process Jupyter Notebooks and PDF documents "
        "into structured JSON."
    )

    documents = get_uploaded_documents()

    if not documents:

        st.warning(
            "Please upload a Jupyter Notebook or PDF first."
        )

    else:

        document_options = {
            f"{item['original_name']}": item
            for item in documents
        }

        selected_name = st.selectbox(
            "Select a document",
            list(document_options.keys())
        )

        selected_file = document_options[selected_name]

        if st.button(
            "Process Document",
            type="primary"
        ):

            source_path = (
                UPLOAD_DIR / selected_file["stored_name"]
            )

            output_path = (
                PROCESSED_DIR /
                f"{selected_file['stored_name']}.json"
            )

            try:

                with st.spinner(
                    "Extracting document content..."
                ):

                    document = process_document(
                        file_path=source_path,
                        output_path=output_path,
                        original_filename=selected_name
                    )

                st.session_state[
                    "processed_notebooks"
                ][selected_file["stored_name"]] = {

                    "document": document,

                    "output_path": str(output_path)

                }

                st.success(
                    "Document processed successfully!"
                )

            except Exception as error:

                st.error(
                    f"Document processing failed: {error}"
                )

        processed_item = st.session_state[
            "processed_notebooks"
        ].get(selected_file["stored_name"])

        if processed_item:

            document = processed_item["document"]

            st.divider()

            st.subheader("Processing Summary")

            document_type = document.get("document_type")

            if document_type == "pdf_document":

                summary = document.get("summary", {})

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Total Pages",
                    summary.get("total_pages", 0)
                )

                col2.metric(
                    "Pages With Text",
                    summary.get("pages_with_text", 0)
                )

                col3.metric(
                    "Total Words",
                    summary.get("total_words", 0)
                )

                if summary.get("pages_with_text", 0) == 0:

                    st.warning(
                        "No selectable text was found. "
                        "This PDF may be scanned and require OCR."
                    )

                st.subheader("Extracted PDF Pages")

                for page in document.get("pages", []):

                    with st.expander(
                        f"Page {page['page_number']}"
                    ):

                        if page["text"]:

                            st.text_area(
                                "Extracted Text",
                                value=page["text"],
                                height=200,
                                disabled=True,
                                key=(
                                    f"pdf_{selected_file['stored_name']}_"
                                    f"{page['page_number']}"
                                )
                            )

                        else:

                            st.info(
                                "No selectable text found on this page."
                            )

            elif document_type == "jupyter_notebook":

                display_notebook_summary(document)

                environment = document.get(
                    "environment", {}
                )

                st.write("### Notebook Environment")

                st.write(
                    "**Programming Language:**",
                    environment.get(
                        "programming_language"
                    ) or "Unknown"
                )

                st.write(
                    "**Kernel:**",
                    environment.get(
                        "kernel_display_name"
                    ) or "Unknown"
                )

                st.subheader("Notebook Cells")

                for cell in document.get("cells", []):

                    cell_title = (
                        f"Cell {cell['cell_number']} "
                        f"({cell['cell_type']})"
                    )

                    with st.expander(cell_title):

                        if cell.get("source"):

                            st.text_area(
                                "Cell Content",
                                value=cell["source"],
                                height=150,
                                disabled=True,
                                key=(
                                    f"cell_{selected_file['stored_name']}_"
                                    f"{cell['cell_number']}"
                                )
                            )

                        for output in cell.get("outputs", []):

                            if output.get("text"):
                                st.text(output["text"])

                            if output.get("has_image"):
                                st.caption(
                                    "This cell contains an image output."
                                )

            json_path = Path(
                processed_item["output_path"]
            )

            if json_path.exists():

                with open(json_path, "rb") as file:

                    st.download_button(
                        "Download Structured JSON",
                        data=file.read(),
                        file_name=json_path.name,
                        mime="application/json"
                    )

# --------------------------------------------------
# PDF PROCESSING
# --------------------------------------------------

elif page == "PDF Processing":

    st.title("📄 PDF Processing")

    st.write(
        "Extract text from PDF documents, including "
        "scanned pages and image-based content using OCR."
    )

    pdf_files = [
        item
        for item in st.session_state["uploaded_files"]
        if Path(item["original_name"]).suffix.lower() == ".pdf"
        and (UPLOAD_DIR / item["stored_name"]).exists()
    ]

    if not pdf_files:

        st.warning(
            "Please upload a PDF file first."
        )

    else:

        pdf_options = {
            item["original_name"]: item
            for item in pdf_files
        }

        selected_name = st.selectbox(
            "Select a PDF document",
            list(pdf_options.keys())
        )

        selected_file = pdf_options[selected_name]

        language = st.selectbox(
            "OCR Language",
            options=["eng"],
            format_func=lambda value: "English"
        )

        if st.button(
            "Process PDF",
            type="primary"
        ):

            source_path = (
                UPLOAD_DIR / selected_file["stored_name"]
            )

            output_path = (
                PROCESSED_DIR /
                f"{selected_file['stored_name']}.json"
            )

            try:

                with st.spinner(
                    "Extracting PDF text and running OCR..."
                ):

                    document = process_pdf(
                        pdf_path=source_path,
                        output_path=output_path,
                        original_filename=selected_name,
                        language=language
                    )

                st.session_state[
                    "processed_notebooks"
                ][selected_file["stored_name"]] = {
                    "document": document,
                    "output_path": str(output_path)
                }

                st.success(
                    "PDF processed successfully!"
                )

            except Exception as error:

                st.error(
                    f"PDF processing failed: {error}"
                )

        processed_item = st.session_state[
            "processed_notebooks"
        ].get(selected_file["stored_name"])

        if processed_item:

            document = processed_item["document"]

            st.divider()

            st.subheader("PDF Processing Summary")

            summary = document["summary"]

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Total Pages",
                summary["total_pages"]
            )

            col2.metric(
                "OCR Pages",
                summary["ocr_pages"]
            )

            col3.metric(
                "Pages with Images",
                summary["pages_with_images"]
            )

            col4.metric(
                "Total Words",
                summary["total_words"]
            )

            st.divider()

            st.subheader("Extracted Page Content")

            for page in document["cells"]:

                with st.expander(
                    f"Page {page['page_number']} "
                    f"({page['extraction_method']})"
                ):

                    st.caption(
                        f"OCR used: {page['ocr_used']} | "
                        f"Images: {page['image_count']} | "
                        f"Words: {page['word_count']}"
                    )

                    st.text_area(
                        "Extracted Text",
                        value=page["source"],
                        height=200,
                        disabled=True,
                        key=(
                            f"pdf_page_"
                            f"{selected_file['stored_name']}_"
                            f"{page['page_number']}"
                        )
                    )

            json_path = Path(
                processed_item["output_path"]
            )

            if json_path.exists():

                with open(json_path, "rb") as file:

                    st.download_button(
                        "Download Structured JSON",
                        data=file.read(),
                        file_name=json_path.name,
                        mime="application/json"
                    )

# --------------------------------------------------
# VOICE OUTPUT
# --------------------------------------------------

elif page == "Voice Output":

    st.title("🔊 Voice Output")

    st.write(
        "Generate spoken narration from a processed notebook."
    )

    processed_notebooks = st.session_state[
        "processed_notebooks"
    ]

    if not processed_notebooks:

        st.warning(
            "No processed notebooks found. "
            "Please process a notebook first."
        )

    else:

        notebook_names = list(processed_notebooks.keys())

        selected_notebook = st.selectbox(
            "Select a processed notebook",
            notebook_names,
            format_func=lambda name: (
                processed_notebooks[name]["document"].get(
                    "source_file", name
                )
            )
        )

        selected_item = processed_notebooks[selected_notebook]
        document = selected_item["document"]

        narration_text = build_narration_text(document)

        st.write("Document Type:", document.get("document_type"))
        st.write("Total extracted pages/cells:", len(document.get("cells", [])))
        st.write("Narration Characters:", len(narration_text))

        if document.get("cells"):
            st.write("First page extracted text:")
            st.text(document["cells"][0].get("source", "")[:1000])

        st.divider()

        st.subheader("Narration Content")

        if not narration_text:

            st.warning(
                "No readable Markdown or text outputs were found "
                "in this notebook."
            )

        else:

            word_count = len(narration_text.split())

            st.metric(
                "Narration Word Count",
                word_count
            )

            with st.expander("Preview narration text"):

                st.text_area(
                    "Text to be converted into speech",
                    value=narration_text,
                    height=250,
                    disabled=True
                )

            st.divider()

            st.subheader("Voice Settings")

            try:
                voices = get_available_voices()

            except Exception as error:
                voices = []
                st.error(
                    f"Unable to load Windows voices: {error}"
                )

            if voices:

                voice_labels = [
                    f"{voice['name']} (Voice {index + 1})"
                    for index, voice in enumerate(voices)
                ]

                selected_voice_label = st.selectbox(
                    "Select Voice",
                    voice_labels
                )

                selected_voice_index = voice_labels.index(
                    selected_voice_label
                )

                selected_voice_id = voices[
                    selected_voice_index
                ]["id"]

                col1, col2 = st.columns(2)

                with col1:
                    speaking_rate = st.slider(
                        "Speaking Speed",
                        min_value=100,
                        max_value=220,
                        value=160,
                        step=10
                    )

                with col2:
                    volume = st.slider(
                        "Volume",
                        min_value=0.1,
                        max_value=1.0,
                        value=1.0,
                        step=0.1
                    )

                st.caption(
                    "Lower speaking speed is slower. "
                    "Higher speaking speed is faster."
                )

                if st.button(
                    "Generate Audio",
                    type="primary",
                    disabled=not narration_text
                ):

                    audio_filename = (
                        f"{Path(selected_notebook).stem}_narration.wav"
                    )

                    audio_path = AUDIO_DIR / audio_filename

                    try:
                        with st.spinner(
                            "Generating voice narration..."
                        ):

                            generate_audio(
                                text=narration_text,
                                output_path=audio_path,
                                rate=speaking_rate,
                                volume=volume,
                                voice_id=selected_voice_id
                            )

                        st.session_state[
                            "latest_generated_audio"
                        ] = str(audio_path)

                        st.success(
                            "Audio generated successfully!"
                        )

                    except Exception as error:
                        st.error(
                            f"Audio generation failed: {error}"
                        )

                latest_audio = st.session_state.get(
                    "latest_generated_audio"
                )

                if latest_audio:

                    latest_audio_path = Path(latest_audio)

                    if latest_audio_path.exists():

                        st.divider()
                        st.subheader("🎧 Audio Playback")

                        audio_bytes = latest_audio_path.read_bytes()

                        st.audio(
                            audio_bytes,
                            format="audio/wav"
                        )

                        st.download_button(
                            "Download Audio",
                            data=audio_bytes,
                            file_name=latest_audio_path.name,
                            mime="audio/wav"
                        )

                        st.caption(
                            f"Saved at: {latest_audio_path}"
                        )

            else:
                st.warning(
                    "No Windows voices were detected. "
                    "Check that Windows has a speech voice installed."
                )


# --------------------------------------------------
# TRAINING CONFIGURATION
# --------------------------------------------------

elif page == "Training Configuration":

    st.title("⚙️ Training Configuration")

    st.write(
        "Training configuration options will be expanded "
        "in future stages."
    )

    st.info(
        "Current voice settings are available on the "
        "Voice Output page."
    )


# --------------------------------------------------
# MY TRAINING SESSIONS
# --------------------------------------------------

elif page == "My Training Sessions":

    st.title("📚 My Training Sessions")
    processed_notebooks = st.session_state[
    "processed_notebooks"
]

    st.subheader("Uploaded Materials")

    if st.session_state["uploaded_files"]:

        for item in st.session_state["uploaded_files"]:
            st.write(
                f"📄 {item['original_name']}"
            )

    else:
        st.info("No uploaded materials.")

    st.divider()

    st.subheader("Processed Notebooks")

    if processed_notebooks:

        for stored_name, item in processed_notebooks.items():

            document = item["document"]

            st.write(
                "📓",
                document.get("source_file", stored_name)
            )

    else:
        st.info("No processed notebooks.")

    st.divider()

    st.subheader("Generated Audio")

    audio_files = list(AUDIO_DIR.glob("*.wav"))

    if audio_files:

        for audio_file in audio_files:
            st.write(f"🔊 {audio_file.name}")

    else:
        st.info("No audio files generated yet.")


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.sidebar.divider()

st.sidebar.caption(
    "Virtual AI Trainer | Stage 3B"
)
