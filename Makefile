PYTHON ?= python

.PHONY: seed test dev
seed:
	"$(PYTHON)" -m data.generate
	"$(PYTHON)" -m backend.app.seed

test:
	"$(PYTHON)" -m pytest -q backend/tests

dev:
	"$(PYTHON)" -m uvicorn backend.app.main:app --reload
