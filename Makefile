PYTHON ?= python3

.PHONY: run test benchmark

run:
	$(PYTHON) run.py demo

test:
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

benchmark:
	$(PYTHON) run.py benchmark

