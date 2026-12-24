PY = .venv/bin/python

.PHONY: spike build test web

# Prove the data and the map transform on one real series
spike:
	$(PY) spike/spike.py

# Find pushes and responses on one map and write pooled counts
build:
	$(PY) -m wst.build haven

test:
	$(PY) -m pytest -q tests
