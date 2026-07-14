PYTHON ?= python
PIP ?= pip

.PHONY: install dev docs lint test build-binary docs-serve docs-build

install:
	$(PIP) install -e .

dev:
	$(PIP) install -e .[dev]

docs:
	$(PIP) install -e .[docs]

lint:
	ruff check .

test:
	pytest

build-binary:
	$(PIP) install -e . pyinstaller
	pyinstaller --onefile --name hawkbit --paths src scripts/pyinstaller_entrypoint.py

docs-serve:
	$(PIP) install -e .[docs]
	mkdocs serve

docs-build:
	$(PIP) install -e .[docs]
	mkdocs build --strict
