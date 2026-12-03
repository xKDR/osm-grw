SHELL := /bin/bash
PYTHON ?= python
QUARTER ?= latest

.PHONY: help setup run dry-run status validate publish clean test

help:
	@echo "make setup                       Create the environment and fetch models"
	@echo "make run                         Run the latest complete quarter"
	@echo "make run QUARTER=2026q3          Run a specific quarter"
	@echo "make dry-run                     Resolve inputs without downloading"
	@echo "make status                      Show run history"
	@echo "make validate QUARTER=2026q3     Re-run validation gates"
	@echo "make publish QUARTER=2026q3      Republish outputs"
	@echo "make clean                       Remove intermediate run data"
	@echo ""
	@echo "Required: export PLANET_API_KEY=..."

setup:
	bash scripts/setup.sh

run:
	$(PYTHON) -m osm_grw.cli run --quarter $(QUARTER)

dry-run:
	$(PYTHON) -m osm_grw.cli run --quarter $(QUARTER) --dry-run

status:
	$(PYTHON) -m osm_grw.cli status

validate:
	$(PYTHON) -m osm_grw.cli validate --quarter $(QUARTER)

publish:
	$(PYTHON) -m osm_grw.cli publish --quarter $(QUARTER)

test:
	$(PYTHON) -m unittest discover -s tests -v

clean:
	rm -rf runs/*/imagery runs/*/crops runs/*/predictions
