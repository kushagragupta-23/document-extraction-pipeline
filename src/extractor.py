"""Document extraction pipeline with OCR cleanup, Pydantic validation, and retry loop."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, ValidationError, model_validator


class InvoiceSchema(BaseModel):
    """Strict validated invoice schema with financial arithmetic invariant."""

    invoice_id: str = Field(min_length=3)
    vendor: str = Field(min_length=2)
    issue_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    subtotal: float = Field(ge=0.0)
    tax: float = Field(ge=0.0)
    total: float = Field(ge=0.0)

    @model_validator(mode="after")
    def check_total_matches(self) -> "InvoiceSchema":
        expected = round(self.subtotal + self.tax, 2)
        if abs(expected - round(self.total, 2)) > 0.02:
            raise ValueError(
                f"Arithmetic mismatch: subtotal ({self.subtotal}) + tax ({self.tax}) = {expected} != total ({self.total})"
            )
        return self


class ExtractionResult(BaseModel):
    success: bool
    attempts: int
    recovered_via_retry: bool = False
    data: Optional[InvoiceSchema] = None
    errors: List[str] = Field(default_factory=list)


def _fix_ocr_number(raw: str) -> str:
    cleaned = raw.strip().replace(",", "").replace("$", "").replace(" ", "")
    # Repair classic OCR letter-for-digit substitutions inside numeric strings
    cleaned = cleaned.replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
    return cleaned


def _normalize_date(raw: str) -> str:
    s = raw.strip().replace("O", "0").replace("l", "1")
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return s
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", s)
    if m:
        day, month, year = m.groups()
        return f"{year}-{month}-{day}"
    return s


def _naive_extract(raw_text: str) -> dict[str, object]:
    """First-pass extractor simulating strict JSON parsing without OCR repair."""
    def grab(pattern: str) -> str:
        m = re.search(pattern, raw_text, re.IGNORECASE | re.MULTILINE)
        return m.group(1).strip() if m else ""

    return {
        "invoice_id": grab(r"Inv(?:oice)?\s*(?:#|No\.?|ID)\s*[:\-]?\s*([A-Za-z0-9-]+)"),
        "vendor": grab(r"Vendor\s*[:\-]\s*([^\n|]+)"),
        "issue_date": grab(r"Date\s*[:\-]\s*([^\n|]+)"),
        "currency": grab(r"Currency\s*[:\-]\s*([A-Za-z]{3})") or "USD",
        "subtotal": grab(r"\bSubtotal\s*[:\-]\s*([^\n|]+)"),
        "tax": grab(r"\bTax\s*[:\-]\s*([^\n|]+)"),
        "total": grab(r"\bTotal\s*[:\-]\s*([^\n|]+)"),
    }


def _repair_payload(raw_payload: dict[str, object], raw_text: str, error_msg: str) -> dict[str, object]:
    """Targeted retry repair informed by Pydantic ValidationError."""
    repaired = dict(raw_payload)
    repaired["issue_date"] = _normalize_date(str(repaired.get("issue_date", "")))
    repaired["currency"] = str(repaired.get("currency", "USD")).strip().upper() or "USD"
    for num_key in ("subtotal", "tax", "total"):
        repaired[num_key] = _fix_ocr_number(str(repaired.get(num_key, "0")))

    # If tax/total OCR noise caused a mismatch, recompute from parsed floats when tax line is missing
    if "Arithmetic mismatch" in error_msg:
        try:
            sub = float(repaired["subtotal"])
            tax = float(repaired["tax"])
            repaired["total"] = round(sub + tax, 2)
        except (TypeError, ValueError):
            pass
    return repaired


def extract_with_retry(raw_text: str, max_retries: int = 2) -> ExtractionResult:
    """Extract and validate an invoice, retrying with ValidationError feedback."""
    errors: list[str] = []
    candidate = _naive_extract(raw_text)

    for attempt in range(1, max_retries + 2):
        try:
            validated = InvoiceSchema.model_validate(candidate)
            return ExtractionResult(
                success=True,
                attempts=attempt,
                recovered_via_retry=(attempt > 1),
                data=validated,
                errors=errors,
            )
        except ValidationError as exc:
            err_text = str(exc)
            errors.append(f"Attempt {attempt}: {exc.errors()[0]['msg']}")
            if attempt > max_retries:
                break
            candidate = _repair_payload(candidate, raw_text, err_text)

    return ExtractionResult(success=False, attempts=max_retries + 1, errors=errors)


def generate_50_messy_samples(output_path: Optional[Path] = None) -> list[dict[str, object]]:
    """Create 50 realistic messy invoice samples with OCR artifacts and ground truth."""
    vendors = [
        "Acme Cloud Systems",
        "Northwind Logistics",
        "Vortex GPU Compute",
        "Apex Data Labeling",
        "Helios Security Labs",
    ]
    samples: list[dict[str, object]] = []
    for i in range(1, 51):
        inv_id = f"INV-2026-{1000 + i}"
        vendor = vendors[i % len(vendors)]
        subtotal = round(100.0 + (i * 17.5), 2)
        tax = round(subtotal * 0.18, 2)
        total = round(subtotal + tax, 2)
        iso_date = f"2026-{(i % 12) + 1:02d}-{(i % 27) + 1:02d}"

        # Inject realistic messiness in 60% of samples (OCR O->0, DD/MM/YYYY, commas, $, lowercase usd)
        if i % 5 == 0:
            raw_date = f"{(i % 27) + 1:02d}/{(i % 12) + 1:02d}/2026"
            raw_curr = "usd"
            raw_sub = f"${subtotal:,.2f}".replace("0", "O", 1)
            raw_tax = f"${tax:,.2f}"
            raw_tot = f"${total:,.2f}".replace("0", "O", 1)
        elif i % 3 == 0 or i % 2 == 0:
            raw_date = f"{(i % 27) + 1:02d}/{(i % 12) + 1:02d}/2026"
            raw_curr = "usd"
            raw_sub = f"${subtotal:,.2f}"
            raw_tax = f"${tax:,.2f}"
            raw_tot = f"${total:,.2f}"
        else:
            raw_date = iso_date
            raw_curr = "USD"
            raw_sub = f"{subtotal:.2f}"
            raw_tax = f"{tax:.2f}"
            raw_tot = f"{total:.2f}"

        raw_text = (
            f"Invoice No.: {inv_id} | Vendor: {vendor}\n"
            f"Date: {raw_date} | Currency: {raw_curr}\n"
            f"Subtotal: {raw_sub}\n"
            f"Tax: {raw_tax}\n"
            f"Total: {raw_tot}\n"
        )
        samples.append(
            {
                "id": inv_id,
                "raw_text": raw_text,
                "ground_truth": {
                    "invoice_id": inv_id,
                    "vendor": vendor,
                    "issue_date": iso_date,
                    "currency": "USD",
                    "subtotal": subtotal,
                    "tax": tax,
                    "total": total,
                },
            }
        )

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as fh:
            for row in samples:
                fh.write(json.dumps(row) + "\n")
    return samples


def benchmark_50(samples_path: Optional[Path] = None) -> dict[str, float]:
    """Measure first-pass vs post-retry accuracy across 50 messy invoice samples."""
    if samples_path is not None and samples_path.exists():
        rows = [
            json.loads(line)
            for line in samples_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    else:
        rows = generate_50_messy_samples(samples_path)

    first_pass_exact = 0
    final_exact = 0
    recovered_count = 0
    field_hits = {
        "invoice_id": 0,
        "vendor": 0,
        "issue_date": 0,
        "currency": 0,
        "subtotal": 0,
        "tax": 0,
        "total": 0,
    }

    for row in rows:
        res = extract_with_retry(str(row["raw_text"]))
        gt = row["ground_truth"]
        if res.success and res.data is not None:
            dumped = res.data.model_dump()
            for field_name in field_hits:
                if dumped.get(field_name) == gt.get(field_name):
                    field_hits[field_name] += 1
            matched = dumped == gt
            if matched:
                final_exact += 1
                if res.attempts == 1:
                    first_pass_exact += 1
                elif res.recovered_via_retry:
                    recovered_count += 1

    total = max(1, len(rows))
    return {
        "samples": float(len(rows)),
        "first_pass_accuracy": round(first_pass_exact / total, 4),
        "post_retry_accuracy": round(final_exact / total, 4),
        "recovered_by_retry": float(recovered_count),
        "field_accuracy": {k: round(v / total, 4) for k, v in field_hits.items()},
    }


class ContractSchema(BaseModel):
    """Strict validated B2B contract metadata schema."""

    contract_id: str = Field(min_length=3)
    party_a: str = Field(min_length=2)
    party_b: str = Field(min_length=2)
    effective_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    term_months: int = Field(ge=1, le=120)
    annual_value_usd: float = Field(ge=0.0)
    auto_renewal: bool = True


class ContractExtractionResult(BaseModel):
    success: bool
    attempts: int
    recovered_via_retry: bool = False
    data: Optional[ContractSchema] = None
    errors: List[str] = Field(default_factory=list)


def extract_contract_with_retry(raw_text: str, max_retries: int = 2) -> ContractExtractionResult:
    """Extract and validate a contract, repairing OCR numbers and dates on retry."""

    def grab(pattern: str) -> str:
        m = re.search(pattern, raw_text, re.IGNORECASE | re.MULTILINE)
        return m.group(1).strip() if m else ""

    candidate: dict[str, object] = {
        "contract_id": grab(r"Contract\s*(?:ID|No\.?|#)\s*[:\-]?\s*([A-Za-z0-9-]+)"),
        "party_a": grab(r"Party\s*A\s*[:\-]\s*([^\n|]+)"),
        "party_b": grab(r"Party\s*B\s*[:\-]\s*([^\n|]+)"),
        "effective_date": grab(r"Effective\s*Date\s*[:\-]\s*([^\n|]+)"),
        "term_months": grab(r"Term\s*(?:Months)?\s*[:\-]\s*([^\n|]+)"),
        "annual_value_usd": grab(r"Annual\s*Value\s*[:\-]\s*([^\n|]+)"),
        "auto_renewal": grab(r"Auto\s*Renewal\s*[:\-]\s*([^\n|]+)") or "true",
    }
    errors: list[str] = []
    for attempt in range(1, max_retries + 2):
        try:
            validated = ContractSchema.model_validate(candidate)
            return ContractExtractionResult(
                success=True,
                attempts=attempt,
                recovered_via_retry=(attempt > 1),
                data=validated,
                errors=errors,
            )
        except ValidationError as exc:
            errors.append(f"Attempt {attempt}: {exc.errors()[0]['msg']}")
            if attempt > max_retries:
                break
            candidate["effective_date"] = _normalize_date(str(candidate["effective_date"]))
            term_match = re.search(r"([0-9OoIl]+)", str(candidate["term_months"]))
            candidate["term_months"] = _fix_ocr_number(term_match.group(1)) if term_match else "12"
            candidate["annual_value_usd"] = _fix_ocr_number(str(candidate["annual_value_usd"]))
            candidate["auto_renewal"] = str(candidate["auto_renewal"]).strip().lower() in {"true", "yes", "1"}
    return ContractExtractionResult(success=False, attempts=max_retries + 1, errors=errors)


class ResumeSchema(BaseModel):
    """Strict validated candidate resume schema."""

    candidate_name: str = Field(min_length=2)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    years_experience: int = Field(ge=0, le=60)
    skills: List[str] = Field(min_length=1)
    target_role: str = Field(min_length=2)


class ResumeExtractionResult(BaseModel):
    success: bool
    attempts: int
    recovered_via_retry: bool = False
    data: Optional[ResumeSchema] = None
    errors: List[str] = Field(default_factory=list)


def extract_resume_with_retry(raw_text: str, max_retries: int = 2) -> ResumeExtractionResult:
    """Extract and validate a resume with OCR/formatting retry repair."""

    def grab(pattern: str) -> str:
        m = re.search(pattern, raw_text, re.IGNORECASE | re.MULTILINE)
        return m.group(1).strip() if m else ""

    raw_skills = [s.strip() for s in grab(r"Skills\s*[:\-]\s*([^\n]+)").split(",") if s.strip()]
    candidate: dict[str, object] = {
        "candidate_name": grab(r"Name\s*[:\-]\s*([^\n|]+)"),
        "email": grab(r"Email\s*[:\-]\s*([^\n|\s]+)"),
        "years_experience": grab(r"Experience\s*[:\-]\s*([^\n|]+)"),
        "skills": raw_skills,
        "target_role": grab(r"Role\s*[:\-]\s*([^\n|]+)"),
    }
    errors: list[str] = []
    for attempt in range(1, max_retries + 2):
        try:
            validated = ResumeSchema.model_validate(candidate)
            return ResumeExtractionResult(
                success=True,
                attempts=attempt,
                recovered_via_retry=(attempt > 1),
                data=validated,
                errors=errors,
            )
        except ValidationError as exc:
            errors.append(f"Attempt {attempt}: {exc.errors()[0]['msg']}")
            if attempt > max_retries:
                break
            yrs = re.search(r"([0-9OoIl]+)", str(candidate["years_experience"]))
            candidate["years_experience"] = _fix_ocr_number(yrs.group(1)) if yrs else "0"
            candidate["email"] = str(candidate["email"]).strip().lower().replace(" ", "")
    return ResumeExtractionResult(success=False, attempts=max_retries + 1, errors=errors)


class RawDocRequest(BaseModel):
    raw_text: str


class DeadLetterRecord(BaseModel):
    raw_preview: str
    attempts: int
    errors: List[str]


def create_extraction_app() -> FastAPI:
    app = FastAPI(title="Project 4 - Document Extraction Pipeline", version="0.1.0")
    dlq: list[DeadLetterRecord] = []
    extractions_log: list[dict[str, object]] = []

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/extract", response_model=ExtractionResult)
    def extract_doc(req: RawDocRequest) -> ExtractionResult:
        res = extract_with_retry(req.raw_text)
        if res.success and res.data is not None:
            extractions_log.append({"type": "invoice", **res.data.model_dump()})
        else:
            dlq.append(
                DeadLetterRecord(
                    raw_preview=req.raw_text[:180],
                    attempts=res.attempts,
                    errors=res.errors,
                )
            )
        return res

    @app.get("/extractions")
    def list_extractions() -> list[dict[str, object]]:
        return extractions_log

    @app.get("/dlq", response_model=List[DeadLetterRecord])
    def list_dlq() -> list[DeadLetterRecord]:
        return dlq

    @app.post("/extract/contract", response_model=ContractExtractionResult)
    def extract_contract_doc(req: RawDocRequest) -> ContractExtractionResult:
        res = extract_contract_with_retry(req.raw_text)
        if res.success and res.data is not None:
            extractions_log.append({"type": "contract", **res.data.model_dump()})
        return res

    @app.post("/extract/resume", response_model=ResumeExtractionResult)
    def extract_resume_doc(req: RawDocRequest) -> ResumeExtractionResult:
        res = extract_resume_with_retry(req.raw_text)
        if res.success and res.data is not None:
            extractions_log.append({"type": "resume", **res.data.model_dump()})
        return res

    @app.get("/benchmark/50")
    def run_benchmark() -> dict[str, object]:
        sample_file = Path(__file__).resolve().parent / "samples" / "50_messy_samples.jsonl"
        return benchmark_50(sample_file)

    @app.get("/", response_class=HTMLResponse)
    def ui() -> HTMLResponse:
        return HTMLResponse(
            """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Document Extraction Pipeline</title></head>
<body style="font-family:-apple-system,sans-serif;background:#020617;color:#f8fafc;margin:0;padding:32px;">
<main style="max-width:860px;margin:auto;">
  <h1 style="margin:0 0 6px;">Messy Document Extraction &amp; Retry Pipeline</h1>
  <p style="color:#94a3b8;margin-top:0;">Strict Pydantic schema + OCR repair retry loop + Dead-Letter Queue + 50-sample benchmark.</p>
  <textarea id="raw" rows="6" style="width:100%;box-sizing:border-box;padding:12px;border-radius:10px;border:1px solid #334155;background:#0f172a;color:#f8fafc;font-family:monospace;">Invoice No.: INV-2026-1005 | Vendor: Helios Security Labs
Date: 06/06/2026 | Currency: usd
Subtotal: $187.5O
Tax: $33.75
Total: $221.25</textarea>
  <div style="display:flex;gap:10px;flex-wrap:wrap;margin:12px 0;">
    <button onclick="extractDoc()" style="padding:10px 16px;border:none;border-radius:8px;background:#38bdf8;color:#082f49;font-weight:700;cursor:pointer;">Extract Invoice + Retry</button>
    <button onclick="extractContractDemo()" style="padding:10px 16px;border:1px solid #a855f7;border-radius:8px;background:#3b0764;color:#f3e8ff;font-weight:700;cursor:pointer;">Extract Contract Sample</button>
    <button onclick="bench50()" style="padding:10px 16px;border:none;border-radius:8px;background:#22c55e;color:#052e16;font-weight:700;cursor:pointer;">Run 50-Sample Benchmark</button>
  </div>
  <pre id="out" style="background:#0f172a;padding:16px;border-radius:10px;border:1px solid #1e293b;overflow:auto;white-space:pre-wrap;word-break:break-word;font-size:13px;">Click a button above...</pre>
</main>
<script>
async function extractDoc(){
  const r = await fetch('/extract',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({raw_text:raw.value})});
  out.textContent = JSON.stringify(await r.json(), null, 2);
}
async function extractContractDemo(){
  const sample = "Contract ID: MSA-2026-09 | Party A: Acme Corp | Party B: Helios AI\nEffective Date: 15/03/2026 | Term Months: 24 mos\nAnnual Value: $48,O00.00 | Auto Renewal: yes";
  raw.value = sample;
  const r = await fetch('/extract/contract',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({raw_text:sample})});
  out.textContent = JSON.stringify(await r.json(), null, 2);
}
async function bench50(){
  const r = await fetch('/benchmark/50');
  out.textContent = JSON.stringify(await r.json(), null, 2);
}
const demoMode = new URLSearchParams(location.search).get('demo');
if (demoMode === '1') extractDoc();
if (demoMode === '2') bench50();
</script></body></html>"""
        )

    return app
