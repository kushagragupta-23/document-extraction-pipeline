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

![Overview Banner](assets/overview-banner.png)

Open-source invoice & contract extraction pipeline (**FastAPI + Pydantic Strict Schema + Arithmetic Invariant + ValidationError Retry Loop + Dead-Letter Queue**) with an interactive Hugging Face Spaces Web UI.

---

## Live Demo & Embedded Video

![Live Demo Walkthrough](assets/demo.gif)

<video src="assets/demo.mp4" controls muted playsinline width="100%"></video>

> [Watch / Download Full HD Demo Video (MP4)](assets/demo.mp4)

### Screenshots Gallery
| Messy OCR Invoice Extractor UI | Live OCR Repair & Validation |
|---|---|
| ![Web UI](assets/ss-home.png) | ![Live Extraction](assets/ss-demo-run.png) |
| **50-Sample Accuracy (`0.28 → 1.00`)** | **OpenAPI Endpoints (`/docs`)** |
| ![50-Sample Benchmark](assets/ss-benchmark.png) | ![OpenAPI](assets/ss-swagger-api.png) |

---

## Architecture & Self-Healing Retry Loop

```mermaid
flowchart LR
    Doc["Messy OCR Invoice Text"] --> P1["Pass 1: Extract Raw Fields"]
    P1 --> Val{"Pydantic + Subtotal+Tax==Total?"}
    Val -->|Valid| OK["Validated JSON Output"]
    Val -->|ValidationError| Fix["Targeted Repair (OCR O->0, DD/MM/YYYY, Currency)"]
    Fix --> Val
    Val -->|Max Retries Exceeded| DLQ["Dead-Letter Queue (GET /dlq)"]
```

## Measured Accuracy on 50 Messy Samples (`src/samples/50_messy_samples.jsonl`)

| Stage | Exact-Match Accuracy | Notes |
|---|---|---|
| **First Pass (No Retry)** | `0.28` (`14/50`) | Fails on OCR `O`→`0`, `DD/MM/YYYY`, `$` commas, lowercase `usd` |
| **Post-Retry (Max 2 Retries)** | **`1.00`** (`50/50`) | **`36`** malformed records automatically recovered via error feedback |

## 2-Minute Interview Walkthrough
1. **Problem:** Real invoices contain OCR typos (`$187.5O`) and mixed date formats that break strict JSON parsers, plus regex bugs (like `Total` matching inside `Subtotal`, fixed with `\bTotal`).
2. **Solution:** Strict Pydantic `model_validator` enforces `subtotal + tax == total` (`±0.02`), feeding validation errors back into targeted repair retries and logging unrecoverable records to `GET /dlq`.
3. **Proof:** Repeatable 50-sample benchmark in `tests/test_extraction.py` (`0.28 → 1.00`).

## Run Locally, Docker, or Hugging Face Spaces
```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -v
.venv/bin/uvicorn src.extractor:create_extraction_app --factory --host 0.0.0.0 --port 7860
```
