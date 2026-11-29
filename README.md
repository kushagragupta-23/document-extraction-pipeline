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

<div align="center">

# 📄 Document Extraction Pipeline

### Invoice & resume extraction with Pydantic strict schemas, arithmetic validation, retry loops & dead-letter queue — benchmarked across 50 messy OCR samples

[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg?style=for-the-badge)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3b82f6.svg?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Tests Passing](https://img.shields.io/badge/Tests-2%2F2%20Passing-brightgreen.svg?style=for-the-badge&logo=pytest&logoColor=white)](tests/)
[![HF Spaces](https://img.shields.io/badge/🤗%20Live%20Demo-HF%20Spaces-FFD21E.svg?style=for-the-badge)](https://huggingface.co/spaces/kushagragupta-23/document-extraction-pipeline)
[![BERT-NER](https://img.shields.io/badge/NLP-BERT--NER%20Entities-blueviolet.svg?style=for-the-badge)](https://huggingface.co/dslim/bert-base-NER)

<br/>

### 🟢 [**▶ Try the Live Demo on Hugging Face Spaces**](https://huggingface.co/spaces/kushagragupta-23/document-extraction-pipeline)
> Paste messy invoice text or a resume — get structured JSON back with validation, NER, and auto-repair.

![Overview Banner](assets/overview-banner.png)

</div>

---

## 🚀 What This Does

A **robust document extraction pipeline** that turns messy OCR invoices and unstructured resumes into validated, structured data — automatically repairing malformed extractions using retry loops with arithmetic invariant checks.

```
Raw OCR Text → Regex + NLP Extraction → Pydantic Strict Validation
                                                │
                                     ✅ Valid → Return structured JSON
                                     ❌ Invalid → Retry with LLM repair
                                     ❌❌ Failed → Dead-letter queue
```

**Benchmarked on 50 messy OCR invoices:**

| Metric | Baseline | ✅ With Retry Loop |
|--------|----------|------------------|
| Exact-match accuracy | 0.28 | **1.00** |
| Malformed outputs repaired | — | **36 / 36** |
| Dead-letter queue | — | **0** |

---

## 🤗 Hugging Face Spaces — Live Demo

> **[https://huggingface.co/spaces/kushagragupta-23/document-extraction-pipeline](https://huggingface.co/spaces/kushagragupta-23/document-extraction-pipeline)**

The live demo lets you:
- 📋 **Extract invoices** — paste messy OCR text and get structured `InvoiceSchema` JSON
- 📄 **Extract resumes** — get `name`, `email`, `skills`, `experience`, `education` as structured JSON
- 🔍 **Named Entity Recognition** — BERT-NER highlights people, orgs, and locations in your document
- 🤖 **Mistral-7B resume parsing** — LLM-powered field extraction for unstructured resume text
- 🔁 **Watch the retry loop** — submit an intentionally malformed invoice to see auto-repair in action
- 📊 **50-sample benchmark** — see the full accuracy comparison (0.28 → 1.00) with one click

Add your `HF_TOKEN` as a Space secret to enable live BERT-NER and Mistral inference.

![Live Demo](assets/demo.gif)

---

## ✨ Key Features

| Feature | Detail |
|---------|--------|
| 📐 **Pydantic Strict Schemas** | `InvoiceSchema` & `ResumeSchema` with arithmetic invariant checks |
| 🔁 **Auto-Repair Retry Loop** | Up to 3 LLM-guided repair attempts before dead-letter |
| 📬 **Dead-Letter Queue** | Unrecoverable extractions quarantined with error traces |
| 🔍 **BERT-NER Entities** | Person, org, location extraction via HF Inference API |
| 🤖 **Mistral Resume Parsing** | Structured JSON resume extraction via Mistral-7B |
| 📊 **50-Sample Benchmark** | Exact-match accuracy measured across messy OCR corpus |
| 🌐 **REST API + UI** | Interactive playground + full OpenAPI spec |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                 Document Extraction Pipeline                  │
│                                                              │
│  POST /extract/invoice                                       │
│  ├── Regex field extraction                                  │
│  ├── Pydantic InvoiceSchema validation                       │
│  │   └── Arithmetic check: line_items sum == total           │
│  └── On failure: LLM repair → retry (max 3) → dead-letter   │
│                                                              │
│  POST /extract/resume                                        │
│  ├── BERT-NER entity extraction (HF API)                     │
│  ├── Mistral-7B structured field extraction (HF API)         │
│  └── Pydantic ResumeSchema validation                        │
│                                                              │
│  GET /benchmark → 50-sample accuracy report                  │
└──────────────────────────────────────────────────────────────┘
```

---

## ⚡ Quick Start

```bash
git clone https://github.com/kushagragupta-23/document-extraction-pipeline
cd document-extraction-pipeline

echo "HF_TOKEN=hf_your_token_here" > .env

pip install -e ".[dev]"
uvicorn src.extractor:create_app --factory --reload
# Open http://localhost:8000
```

```bash
# Or with Docker
docker compose up
```

---

## 🧪 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/extract/invoice` | Extract & validate invoice |
| `POST` | `/extract/resume` | Extract resume fields with LLM |
| `GET` | `/benchmark` | Run 50-sample accuracy benchmark |
| `GET` | `/dead-letter` | View quarantined failed extractions |
| `GET` | `/health` | Health check |
| `GET` | `/docs` | Interactive Swagger UI |

```bash
# Extract an invoice
curl -X POST http://localhost:8000/extract/invoice \
  -H "Content-Type: application/json" \
  -d '{"text": "Invoice #1042\nItem: Consulting 10hrs @ $150 = $1500\nTax: $135\nTotal: $1635"}'
```

---

## 📁 Project Structure

```
document-extraction-pipeline/
├── src/
│   ├── extractor.py       # FastAPI app, schemas, retry logic, dead-letter
│   └── hf_extractor.py    # BERT-NER + Mistral resume extraction
├── tests/
│   └── test_extractor.py  # 2 pytest tests
├── assets/
├── Dockerfile
└── docker-compose.yml
```

---

## 🎬 Screenshots

| Messy OCR Invoice Extractor | Live Repair & Validation |
|---|---|
| ![UI](assets/ss-home.png) | ![Extraction](assets/ss-demo-run.png) |
| **50-Sample Accuracy (0.28→1.00)** | **OpenAPI Docs** |
| ![Benchmark](assets/ss-benchmark.png) | ![Swagger](assets/ss-swagger-api.png) |

---

## 🛠️ Tech Stack

`FastAPI` · `Pydantic` · `BERT-base-NER` · `Mistral-7B-Instruct` · `HF Inference API` · `pytest` · `Docker`

---

## 🔗 Links

| Resource | URL |
|----------|-----|
| 🤗 Live Demo | [huggingface.co/spaces/kushagragupta-23/document-extraction-pipeline](https://huggingface.co/spaces/kushagragupta-23/document-extraction-pipeline) |
| 📦 GitHub | [github.com/kushagragupta-23/document-extraction-pipeline](https://github.com/kushagragupta-23/document-extraction-pipeline) |
| 🔍 BERT-NER Model | [huggingface.co/dslim/bert-base-NER](https://huggingface.co/dslim/bert-base-NER) |
| 🤖 Mistral-7B Model | [huggingface.co/mistralai/Mistral-7B-Instruct-v0.3](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.3) |

---

## 📄 License

MIT © [Kushagra Gupta](https://github.com/kushagragupta-23)
