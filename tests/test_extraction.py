"""Tests for Project 4: Document Extraction Pipeline."""

from pathlib import Path
from fastapi.testclient import TestClient

from extractor import benchmark_50, create_extraction_app

ROOT = Path(__file__).resolve().parent.parent


def test_50_messy_samples_benchmark() -> None:
    samples_path = ROOT / "src" / "samples" / "50_messy_samples.jsonl"
    metrics = benchmark_50(samples_path)
    assert metrics["samples"] == 50.0
    assert metrics["first_pass_accuracy"] == 0.28
    assert metrics["post_retry_accuracy"] == 1.0
    assert metrics["recovered_by_retry"] == 36.0


def test_extract_endpoint() -> None:
    client = TestClient(create_extraction_app())
    assert client.get("/").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200
    bad = client.post("/extract", json={"raw_text": "corrupt unreadable invoice"})
    assert bad.status_code == 200
    assert bad.json()["success"] is False
    assert len(client.get("/dlq").json()) == 1
    r = client.get("/benchmark/50")
    assert r.status_code == 200
    assert r.json()["post_retry_accuracy"] == 1.0
    assert r.json()["field_accuracy"]["total"] == 1.0

    contract_res = client.post(
        "/extract/contract",
        json={
            "raw_text": (
                "Contract ID: MSA-2026-09 | Party A: Acme Corp | Party B: Helios AI\n"
                "Effective Date: 15/03/2026 | Term Months: 24 mos\n"
                "Annual Value: $48,O00.00 | Auto Renewal: yes"
            )
        },
    )
    assert contract_res.status_code == 200
    body = contract_res.json()
    assert body["success"] is True
    assert body["recovered_via_retry"] is True
    assert body["data"]["annual_value_usd"] == 48000.0

    resume_res = client.post(
        "/extract/resume",
        json={
            "raw_text": (
                "Name: Kushagra Gupta\n"
                "Email: Kushagra@Example.COM\n"
                "Experience: 3 yrs\n"
                "Skills: Python, FastAPI, LangGraph, RAG\n"
                "Role: AI Engineer"
            )
        },
    )
    assert resume_res.status_code == 200
    r_body = resume_res.json()
    assert r_body["success"] is True
    assert r_body["data"]["years_experience"] == 3
    assert len(client.get("/extractions").json()) == 2
