import io
import pdfplumber
import docx

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}


def get_extension(filename: str) -> str:
    return filename.lower().rsplit(".", 1)[-1] if "." in filename else ""


def extract_text(filename: str, data: bytes) -> str:
    ext = get_extension(filename)

    if ext == "pdf":
        pages = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                pages.append(page.extract_text() or "")
        return "\n".join(pages).strip()

    if ext == "docx":
        document = docx.Document(io.BytesIO(data))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        # SRS documents often keep requirements in tables
        for table in document.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts).strip()

    if ext == "txt":
        return data.decode("utf-8", errors="ignore").strip()

    raise ValueError("Unsupported file type")