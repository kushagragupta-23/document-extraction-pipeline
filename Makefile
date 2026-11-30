.PHONY: install test run benchmark docker-build clean

install:
	pip install -e ".[dev]"

test:
	pytest -v

run:
	uvicorn src.extractor:create_app --factory --reload --port 8000

benchmark:
	pytest -v tests/test_extraction.py -k test_50_messy_samples_benchmark

docker-build:
	docker build -t document-extractor:latest .

clean:
	rm -rf .pytest_cache __pycache__ src/__pycache__ tests/__pycache__
