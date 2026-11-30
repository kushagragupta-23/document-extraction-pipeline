# Data Provenance

- Primary benchmark: `src/samples/50_messy_samples.jsonl` — deterministic synthetic invoice corpus with OCR-style noise and ground truth.
- Generator: `generate_50_messy_samples()` in `src/extractor.py` reproduces the benchmark deterministically.
- Open-source reference data: [`kushagragupta1998/ai-portfolio-open-data`](https://huggingface.co/datasets/kushagragupta1998/ai-portfolio-open-data) includes a CC-BY-4.0 invoice-extraction sample for external comparison.
- No external dataset is required at runtime.
