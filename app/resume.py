from pathlib import Path

from docx import Document
from pypdf import PdfReader


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages)
    elif suffix == ".docx":
        document = Document(str(path))
        text = "\n".join(p.text for p in document.paragraphs)
    elif suffix in {".txt", ".md"}:
        text = path.read_text(encoding="utf-8", errors="ignore")
    else:
        raise ValueError("Envie o currículo em PDF, DOCX ou TXT.")
    cleaned = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if len(cleaned) < 40:
        raise ValueError("Não consegui ler texto suficiente nesse arquivo.")
    return cleaned
