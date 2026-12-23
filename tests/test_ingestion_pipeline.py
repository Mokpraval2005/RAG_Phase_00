import pytest
from docx import Document

from ingestion_pipeline import extract_docx_pages, fixed_size_chunks, page_to_chunk


def test_fixed_size_chunks_use_500_character_windows_and_100_overlap():
    text = "word " * 300
    chunks = fixed_size_chunks(text)
    assert [len(chunk) for chunk in chunks] == [500, 500, 500, 299]
    assert chunks[0][-100:] == chunks[1][:100]
    assert chunks[1][-100:] == chunks[2][:100]
    assert chunks[2][-100:] == chunks[3][:100]


def test_fixed_size_chunks_validate_arguments_and_empty_input():
    assert fixed_size_chunks(" \n ") == []
    with pytest.raises(ValueError):
        fixed_size_chunks("text", size=100, overlap=100)


def test_page_to_chunk_keeps_document_provenance(tmp_path):
    policy = tmp_path / "example.pdf"
    text = "Policy: Example fees\nEffective date: 2026-01-01\nStatus: CURRENT\nClassification: APPROVED\n" + "x" * 600
    chunks = page_to_chunk(policy, 4, text)
    assert len(chunks) == 2
    assert chunks[0]["metadata"]["source"] == "example.pdf"
    assert chunks[0]["metadata"]["page"] == 4
    assert chunks[0]["metadata"]["effective_date"] == "2026-01-01"


def test_docx_extractor_preserves_manual_page_boundaries(tmp_path):
    path = tmp_path / "policy.docx"
    document = Document()
    document.add_paragraph("First page")
    document.add_page_break()
    document.add_paragraph("Second page")
    document.add_page_break()
    document.add_paragraph("Third page")
    document.save(path)

    pages = extract_docx_pages(path)
    assert pages == [(1, "First page"), (2, "Second page"), (3, "Third page")]
