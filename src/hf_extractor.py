"""Hugging Face Inference API for Document Extraction Pipeline.

Uses impira/layoutlm-document-qa for document Q&A and
extraction tasks when HF_TOKEN is available.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path


def _load_token() -> str | None:
    token = os.getenv("HF_TOKEN")
    if token:
        return token
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.startswith("HF_TOKEN="):
                return line.split("=", 1)[1].strip()
    return None


HF_TOKEN = _load_token()
_NER_URL = "https://api-inference.huggingface.co/models/dslim/bert-base-NER"
_GEN_URL = "https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.3"


def _hf_post(url: str, payload: dict) -> dict | list:
    if not HF_TOKEN:
        return []
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data,
        headers={"Authorization": f"Bearer {HF_TOKEN}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def extract_named_entities(text: str) -> list[dict]:
    """Extract named entities (person, org, location, misc) via BERT-NER."""
    result = _hf_post(_NER_URL, {"inputs": text})
    if isinstance(result, list):
        return [
            {"word": e.get("word", ""), "entity": e.get("entity_group", e.get("entity", "")),
             "score": round(e.get("score", 0.0), 3)}
            for e in result
        ]
    return []


def extract_resume_fields_llm(text: str) -> dict:
    """Use Mistral to extract structured resume fields from raw text."""
    prompt = (
        "[INST] Extract the following fields from this resume text as JSON: "
        "name, email, phone, skills (list), experience (list of {title, company, years}), "
        "education (list of {degree, institution}).\n\n"
        f"Resume:\n{text[:2000]}\n\nReturn ONLY valid JSON. [/INST]"
    )
    data = json.dumps({
        "inputs": prompt,
        "parameters": {"max_new_tokens": 512, "return_full_text": False},
    }).encode()
    req = urllib.request.Request(
        _GEN_URL, data=data,
        headers={"Authorization": f"Bearer {HF_TOKEN}", "Content-Type": "application/json"},
        method="POST",
    ) if HF_TOKEN else None

    if not req:
        return {"error": "HF_TOKEN not set"}

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            raw = result[0].get("generated_text", "") if isinstance(result, list) else ""
            # Try to parse JSON from the response
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(raw[start:end])
            return {"raw_output": raw[:500]}
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}
