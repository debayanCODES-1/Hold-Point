PYTHON ?= python

.PHONY: seed test dev eval frontend
seed:
	"$(PYTHON)" -m data.generate
	"$(PYTHON)" -m backend.app.seed

test:
	"$(PYTHON)" -m pytest -q backend/tests

frontend:
	npm --prefix frontend run build

dev: frontend
	"$(PYTHON)" -m uvicorn backend.app.main:app --reload --no-access-log

eval:
	"$(PYTHON)" -m eval.run_eval
