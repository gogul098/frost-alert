# One command per job. `make prove` runs what CI runs, before anything is pushed.
# Python needs a .venv made as the README says; the web app needs `npm ci` in web/app once.

.PHONY: prove lint test template web web-test web-build local e2e

prove: lint test template web

lint:
	.venv/bin/ruff check .

test:
	.venv/bin/pytest -q

template:
	cfn-lint template.yaml
	python3 -m json.tool statemachine/nightly.asl.json > /dev/null
	for f in scripts/*.sh; do bash -n "$$f"; done

web: web-test web-build

web-test:
	cd web/app && npm run lint && npm test

web-build:
	cd web/app && npm run build

# The app with no AWS: API on 127.0.0.1:8100 over in-memory tables, web app on localhost:5173.
local:
	scripts/run_local.sh

# End-to-end checks against the local API (start `make local` first).
e2e:
	scripts/e2e.sh local
