---
title: Document Extraction Pipeline (50 Messy Samples)
emoji: 📄
colorFrom: purple
colorTo: indigo
sdk: docker
app_port: 7860
license: mit
pinned: false
---

# Document Extraction Pipeline (50 Messy Samples + Retry Loop)

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)
![Tests](https://img.shields.io/badge/Pytest-Passing-brightgreen.svg)
![Hugging Face Spaces](https://img.shields.io/badge/HF%20Spaces-Docker%207860-yellow.svg)

![Overview Banner](assets/overview-banner.png)

> **TL;DR:** An open-source **Invoice & Contract Extraction Pipeline** (**FastAPI + Pydantic Strict Schemas + Arithmetic Invariant + ValidationError Retry Loop + Dead-Letter Queue**) benchmarked across **50 messy OCR invoices**, lifting exact-match accuracy from **`0.28` → `1.00`** (`36` malformed outputs automatically repaired).

---

## Live Demo & Embedded Video

![Live Demo Walkthrough](assets/demo.gif)

<video src="assets/demo.mp4" controls muted playsinline width="100%"></video>

> [Watch / Download Full HD Demo Video (MP4)](assets/demo.mp4)

### Screenshots Gallery
| Messy OCR Invoice & Contract Extractor | Live OCR Repair & Validation |
|---|---|
| ![Web UI](assets/ss-home.png) | ![Live Extraction](assets/ss-demo-run.png) |
| **50-Sample Accuracy (`0.28 → 1.00`)** | **OpenAPI Endpoints (`/docs`)** |
| ![50-Sample Benchmark](assets/ss-benchmark.png) | ![OpenAPI](assets/ss-swagger-api.png) |

---

## Architecture & Self-Healing Retry Loop

```mermaid
flowchart LR
    Doc["Messy Invoice / Contract Text"] --> P1["Pass 1: Raw Extraction"]
    P1 --> Val{"Pydantic + Subtotal+Tax==Total?"}
    Val -->|Valid| OK["Validated JSON Output"]
    Val -->|ValidationError| Fix["Targeted Retry Repair (OCR O->0, l->1, DD/MM/YYYY, Currency)"]
    Fix --> Val
    Val -->|Max Retries Exceeded| DLQ["Dead-Letter Queue (GET /dlq)"]
```

- **Arithmetic & Format Invariants:** `InvoiceSchema` validates ISO dates (`^\d{4}-\d{2}-\d{2}$`), 3-letter uppercase currency, and `abs((subtotal + tax) - total) <= 0.02`. `ContractSchema` validates `contract_id`, parties, effective date, term months (`1–120`), and annual value.
- **Dead-Letter Queue (`GET /dlq`):** Corrupt documents that fail after 2 repair retries are never silently dropped—they are captured with full error history for audit review.

---

## Measured Accuracy on 50 Messy Samples (`src/samples/50_messy_samples.jsonl`)

| Stage | Exact-Match Accuracy | Notes |
|---|---|---|
| **First Pass (No Retry)** | `0.28` (`14/50`) | Fails on OCR `O`→`0` (`$187.5O`), `DD/MM/YYYY`, `$` commas, lowercase `usd` |
| **Post-Retry (Max 2 Retries)** | **`1.00`** (`50/50`) | **`36`** malformed records automatically repaired using `ValidationError` feedback |
| **Per-Field Post-Retry Accuracy** | **`1.00`** across all 7 fields | `invoice_id`, `vendor`, `issue_date`, `currency`, `subtotal`, `tax`, `total` |

---

## Failure Caught & Fixed During Development
1. **Regex Substring Collision (`Total` matching `Subtotal`):** `r"Total\s*[:\-]..."` matched `Subtotal: 117.50` before reaching `Total: 138.65`. Fixed with word boundary `\bTotal\s*[:\-]`.
2. **Letter-Substitution Overreach in `"24 mos"`:** Running OCR `o → 0` over the full string `"24 mos"` turned `"mos"` into `"240"`, failing `term_months <= 120`. Fixed by extracting the leading numeric token before OCR digit normalization.

---

## API Reference & Quick Examples

| Method & Path | Description |
|---|---|
| `GET /` | Interactive Invoice + Contract Extraction Playground |
| `POST /extract` | Extract & validate an invoice (`InvoiceSchema`) with up to 2 repair retries |
| `POST /extract/contract` | Extract & validate a B2B contract (`ContractSchema`) with OCR repair |
| `GET /benchmark/50` | Run the 50-sample messy invoice benchmark + per-field accuracy breakdown |
| `GET /dlq` | Inspect unrecoverable documents in the Dead-Letter Queue |

```bash
# Extract a messy contract with OCR typos ($48,O00.00, 15/03/2026, 24 mos)
curl -s -X POST http://127.0.0.1:7860/extract/contract \
  -H "Content-Type: application/json" \
  -d '{"raw_text":"Contract ID: MSA-2026-09 | Party A: Acme Corp | Party B: Helios AI\nEffective Date: 15/03/2026 | Term Months: 24 mos\nAnnual Value: $48,O00.00 | Auto Renewal: yes"}'
```

---

## 2-Minute Interview Walkthrough
1. **Context:** *"Real financial documents arrive with OCR noise (`O` vs `0`), mixed dates, and inconsistent currencies."*
2. **Design:** *"I enforced strict Pydantic schemas with cross-field arithmetic validation (`subtotal + tax == total`), a targeted error-feedback retry loop, and a Dead-Letter Queue."*
3. **Impact:** *"On 50 messy samples, exact accuracy jumped from `0.28` first-pass to `1.00` post-retry, recovering `36` malformed documents automatically."*

---

## Setup & Deployment

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -v
.venv/bin/uvicorn src.extractor:create_extraction_app --factory --host 0.0.0.0 --port 7860

# Docker / Hugging Face Docker Space (port 7860)
docker build -t document-extraction-pipeline .
docker run -p 7860:7860 document-extraction-pipeline
```

- **Author & License:** Built by **Kushagra Gupta** · MIT License ([LICENSE](LICENSE)).
