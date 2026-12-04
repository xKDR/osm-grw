SHELL := /bin/bash
QUARTER ?= latest
TRIAL ?= 0
FORCE ?= 0
MAINTAINER ?= 0
PY := bash scripts/with_env.sh python
QUARTO := bash scripts/with_env.sh quarto

.DEFAULT_GOAL := all

.PHONY: all bootstrap ensure-env setup run dry-run site release quarterly status validate publish test clean help require-maintainer

all: run

bootstrap:
	bash scripts/bootstrap.sh

ensure-env:
	bash scripts/ensure_env.sh

setup:
	bash scripts/setup.sh

RUN_ARGS := --quarter $(QUARTER)
ifeq ($(TRIAL),1)
RUN_ARGS += --config config/trial.yml --skip-checks
endif
ifeq ($(FORCE),1)
RUN_ARGS += --force
endif

run: bootstrap
	$(PY) -m osm_grw.cli run $(RUN_ARGS)

dry-run: bootstrap
	$(PY) -m osm_grw.cli run --quarter $(QUARTER) --dry-run

# Maintainer-only targets. See docs/maintaining.md.
require-maintainer:
	@if [ "$(MAINTAINER)" != "1" ]; then \
		echo "error: this target is for maintainers, not data users." >&2; \
		echo "       Run 'make' for the data pipeline. Maintainers: set MAINTAINER=1." >&2; \
		exit 1; \
	fi

site: require-maintainer ensure-env
	$(PY) -m osm_grw.cli site --quarter $(QUARTER)
	PLANET_API_KEY="$${PLANET_API_KEY:-dummy}" $(QUARTO) render website

release: require-maintainer ensure-env
	bash scripts/release.sh $(QUARTER)

quarterly: require-maintainer bootstrap
	bash scripts/quarterly.sh $(QUARTER)

status: ensure-env
	$(PY) -m osm_grw.cli status

validate: ensure-env
	$(PY) -m osm_grw.cli validate --quarter $(QUARTER)

publish: ensure-env
	$(PY) -m osm_grw.cli publish --quarter $(QUARTER)

test: ensure-env
	$(PY) -m unittest discover -s tests -v

clean:
	rm -rf runs/*/imagery runs/*/crops runs/*/predictions website/_site website/.quarto dist

help:
	@echo "Data pipeline commands:"
	@echo "  make                         Run the latest complete quarter"
	@echo "  make QUARTER=2026q3          Run a specific quarter"
	@echo "  make TRIAL=1                 Run a 10-tile trial (config/trial.yml)"
	@echo "  make dry-run                 Resolve inputs without downloading"
	@echo "  make status                  Show run history"
	@echo "  make validate QUARTER=...    Re-run validation gates"
	@echo "  make publish QUARTER=...     Republish an existing run"
	@echo "  make test                    Run unit tests"
	@echo "  make clean                   Remove intermediates and build artifacts"
