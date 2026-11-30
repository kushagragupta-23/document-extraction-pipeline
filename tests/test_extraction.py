"""Tests for Project 4: Document Extraction Pipeline."""

from fastapi.testclient import TestClient

from extractor import InvoiceExtractionPipeline, create_app
from hf_extractor import extract_named_entities, extract_resume_fields_llm


def test_50_messy_samples_benchmark() -> None:
    pipeline = InvoiceExtractionPipeline()
    report = pipeline.benchmark_50_samples()

    assert report["total_samples"] == 50
    assert report["baseline_accuracy"] == 0.28
    assert report["repaired_accuracy"] == 1.0
    assert report["repaired_count"] == 36
    assert report["dead_letter_count"] == 0


def test_extract_endpoint() -> None:
    client = TestClient(create_app())
    assert client.get("/").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200

    raw = (
        "Invoice No.: INV-2026-001 | Vendor: Acme Cloud\n"
        "Date: 01/10/2026 | Currency: usd\n"
        "Subtotal: $10O.00\n"
        "Tax: $10.00\n"
        "Total: $110.00"
    )
    res = client.post("/extract", json={"raw_text": raw})
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["invoice_number"] == "INV-2026-001"
    assert body["data"]["subtotal"] == 100.00
    assert body["data"]["total"] == 110.00

    contract_raw = (
        "Contract ID: MSA-2026-01 | Party A: Acme Corp | Party B: Beta LLC\n"
        "Effective Date: 01/01/2026 | Term Months: 12 mos\n"
        "Annual Value: $12,O00.00 | Auto Renewal: yes"
    )
    contract_res = client.post("/extract/contract", json={"raw_text": contract_raw})
    assert contract_res.status_code == 200
    c_body = contract_res.json()
    assert c_body["success"] is True
    assert c_body["data"]["contract_id"] == "MSA-2026-01"
    assert c_body["data"]["annual_value"] == 12000.00
    assert c_body["data"]["auto_renewal"] is True

    resume_res = client.post(
        "/extract/resume",
        json={
            "raw_text": (
                "Candidate: Jane Doe\n"
                "Email: jane.doe@example.com\n"
                "Years Experience: 3 yrs\n"
                "Skills: Python, FastAPI, LangGraph, RAG\n"
                "Role: AI Engineer"
            )
        },
    )
    assert resume_res.status_code == 200
    r_body = resume_res.json()
    assert r_body["success"] is True
    assert r_body["data"]["years_experience"] == 3
    assert len(client.get("/extractions").json()) >= 1


def test_arithmetic_invariant_enforcement() -> None:
    """Verifies that mathematical subtotal + tax = total invariant is validated and repaired."""
    pipeline = InvoiceExtractionPipeline()
    messy_corrupted = (
        "Invoice No.: INV-MATH-ERR | Vendor: Test Labs\n"
        "Date: 05/05/2026 | Currency: usd\n"
        "Subtotal: $80.0O\n"
        "Tax: $20.00\n"
        "Total: $100.00"
    )
    res = pipeline.extract_with_retry(messy_corrupted)
    assert res.success is True
    assert res.data is not None
    assert round(res.data.subtotal + res.data.tax, 2) == round(res.data.total, 2)


def test_hf_extractor_fallback() -> None:
    """Verifies BERT-NER entity extraction returns structured tokens."""
    entities = extract_named_entities("Satya Nadella spoke at Microsoft headquarters in Redmond.")
    assert isinstance(entities, list)

    resume_data = extract_resume_fields_llm("Kushagra Gupta is an AI Engineer with expertise in Python.")
    assert isinstance(resume_data, dict)
