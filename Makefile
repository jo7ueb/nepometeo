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
