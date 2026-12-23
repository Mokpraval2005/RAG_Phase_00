"""Document discovery, extraction, chunking, embedding, and Chroma indexing."""

from __future__ import annotations

import argparse
import hashlib
import logging
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from docx import Document
from pypdf import PdfReader
from pptx import Presentation

from settings import CHROMA_COLLECTION, CHROMA_PATH, EMBEDDING_MODEL_NAME, POLICY_DIR

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)
SUPPORTED_SUFFIXES = {".pdf", ".docx", ".pptx"}


def discover_policy_files() -> list[Path]:
    """Return supported policy files in a stable order."""
    if not POLICY_DIR.exists():
        raise FileNotFoundError(f"Policy directory does not exist: {POLICY_DIR}")
    return sorted(
        (path for path in POLICY_DIR.rglob("*") if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES),
        key=lambda path: str(path).casefold(),
    )


def extract_pdf_pages(path: str | Path) -> list[tuple[int, str]]:
    reader = PdfReader(str(path))
    return [(number, page.extract_text() or "") for number, page in enumerate(reader.pages, start=1)]


def extract_docx_pages(path: str | Path) -> list[tuple[int, str]]:
    document = Document(str(path))
    pages: list[str] = []
    current_page: list[str] = []
    for paragraph in document.paragraphs:
        if paragraph.paragraph_format.page_break_before and current_page:
            pages.append("\n".join(current_page))
            current_page = []
        if paragraph._p.xpath(".//w:br[@w:type='page']"):
            if current_page:
                pages.append("\n".join(current_page))
                current_page = []
            continue
        if paragraph.text.strip():
            current_page.append(paragraph.text)
    if current_page or not pages:
        pages.append("\n".join(current_page))

    tables = [
        " | ".join(cell.text.strip() for row in table.rows for cell in row.cells if cell.text.strip())
        for table in document.tables
    ]
    if tables:
        pages[-1] = "\n".join([pages[-1], *tables])
    return [(number, text) for number, text in enumerate(pages, start=1)]


def extract_pptx_slides(path: str | Path) -> list[tuple[int, str]]:
    presentation = Presentation(str(path))
    pages: list[tuple[int, str]] = []
    for number, slide in enumerate(presentation.slides, start=1):
        lines = [
            shape.text.strip()
            for shape in slide.shapes
            if getattr(shape, "has_text_frame", False) and shape.text.strip()
        ]
        pages.append((number, "\n".join(lines)))
    return pages


def extract_document_pages(path: str | Path) -> list[tuple[int, str]]:
    """Choose the format-specific extractor by file suffix."""
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    extractors = {
        ".pdf": extract_pdf_pages,
        ".docx": extract_docx_pages,
        ".pptx": extract_pptx_slides,
    }
    try:
        extractor = extractors[suffix]
    except KeyError as error:
        raise ValueError(f"Unsupported policy document type: {suffix}") from error
    return extractor(file_path)


def fixed_size_chunks(text: str, size: int = 500, overlap: int = 100) -> list[str]:
    """Split text into character windows with a fixed overlap."""
    if size <= 0:
        raise ValueError("size must be greater than zero")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must be at least zero and smaller than size")
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + size, len(normalized))
        chunks.append(normalized[start:end])
        if end == len(normalized):
            break
        start = end - overlap
    return chunks


def _policy_metadata(path: Path, text: str, page_number: int) -> dict[str, Any]:
    def field(name: str, default: str) -> str:
        match = re.search(rf"(?im)^{re.escape(name)}:\s*(.+?)\s*$", text)
        return match.group(1).strip() if match else default

    return {
        "source": path.name,
        "policy_name": field("Policy", path.stem.replace("_", " ")),
        "effective_date": field("Effective date", "1900-01-01"),
        "status": field("Status", "UNKNOWN").upper(),
        "document_type": path.suffix.lower().lstrip("."),
        "page": int(page_number),
        "is_demo": field("Classification", "UNKNOWN").upper() == "DEMO",
        "record_type": "policy_chunk",
    }


def page_to_chunk(path: str | Path, page_number: int, text: str) -> list[dict[str, Any]]:
    file_path = Path(path)
    metadata = _policy_metadata(file_path, text, page_number)
    chunks: list[dict[str, Any]] = []
    for chunk_number, chunk_text in enumerate(fixed_size_chunks(text), start=1):
        chunk_id = hashlib.sha256(
            f"{file_path.name}:{page_number}:{chunk_number}:{chunk_text}".encode("utf-8")
        ).hexdigest()
        chunks.append(
            {
                "id": chunk_id,
                "text": chunk_text,
                "metadata": {**metadata, "chunk": chunk_number},
            }
        )
    return chunks


def collect_policy_chunks() -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for path in discover_policy_files():
        try:
            pages = extract_document_pages(path)
        except Exception:
            logger.exception("Could not extract policy document %s", path)
            raise
        for page_number, text in pages:
            chunks.extend(page_to_chunk(path, page_number, text))
    return chunks


def load_embedding_model() -> SentenceTransformer:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL_NAME)


def embed_policy_chunks(
    chunks: list[dict[str, Any]], model: SentenceTransformer, batch_size: int = 32
) -> list[list[float]]:
    texts = [f"Represent this document for retrieval: {chunk['text']}" for chunk in chunks]
    if not texts:
        return []
    vectors = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=len(texts) > batch_size,
    )
    return vectors.tolist()


def index_policy_corpus() -> int:
    """Replace the local policy collection with the latest document corpus."""
    import chromadb

    chunks = collect_policy_chunks()
    if not chunks:
        raise ValueError(f"No supported policy documents found in {POLICY_DIR}")
    embeddings = embed_policy_chunks(chunks, load_embedding_model())
    collection = chromadb.PersistentClient(path=str(CHROMA_PATH)).get_or_create_collection(
        name=CHROMA_COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )
    existing = collection.get(where={"record_type": "policy_chunk"}, include=[])
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
    collection.add(
        ids=[chunk["id"] for chunk in chunks],
        documents=[chunk["text"] for chunk in chunks],
        metadatas=[chunk["metadata"] for chunk in chunks],
        embeddings=embeddings,
    )
    logger.info("Indexed %d chunks from %d policy documents", len(chunks), len(discover_policy_files()))
    return len(chunks)


def main() -> None:
    parser = argparse.ArgumentParser(description="Index policy documents into local Chroma.")
    parser.add_argument("command", choices=["index"], help="Operation to run")
    parser.parse_args()
    count = index_policy_corpus()
    print(f"Indexed {count} policy chunks into {CHROMA_PATH}.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
