PYTHON ?= python

.PHONY: lint test fixture guard check
lint:
	$(PYTHON) -m ruff check .
test:
	$(PYTHON) -m unittest discover -s tests -v
fixture:
	$(PYTHON) -m unittest discover -s tests -p test_contract.py -v
guard:
	$(PYTHON) scripts/check_tracked_data.py
check: lint test guard

OPENCODE_DB ?= $(HOME)/.local/share/opencode/opencode.db
.PHONY: export-opencode
export-opencode:
	$(PYTHON) -m nepometeo.export.opencode --authorized --db "$(OPENCODE_DB)" \
		--site "$(SITE)" --start "$(START)" --end "$(END)" \
		--timestamp-unit "$(TIMESTAMP_UNIT)" \
		$(if $(DURATION_UNIT),--duration-unit "$(DURATION_UNIT)") \
		$(if $(COST_UNIT),--cost-unit "$(COST_UNIT)")
