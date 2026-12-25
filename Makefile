PY = .venv/bin/python

.PHONY: spike build test web pushcheck facts

# Prove the data and the map transform on one real series
spike:
	$(PY) spike/spike.py

# Find pushes and responses on one map and write pooled counts
build:
	@$(PY) -m wst.build haven

test:
	$(PY) -m pytest -q tests

# Draw 20 real rounds for a person to mark the push rule right or wrong
pushcheck:
	$(PY) -m wst.pushcheck

# Print every number the entry claims and write docs/facts.json
facts:
	sh scripts/facts.sh
