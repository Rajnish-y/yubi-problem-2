# AI assistance audit log

## Tools used

- OpenAI Codex (GPT-6 in the Codex desktop workspace) assisted with project design, Python implementation, tests, and documentation.
- Python 3.11.0 and its standard library were used to execute the code and tests.

No other LLM, market-data service, or external dataset was used to create the benchmark values.

## Actual generated mistake and correction

The first AI-generated test layout placed unit tests in nested directories without Python package marker files. The initial command `python -m unittest discover -s tests -p 'test_*.py' -v` printed `Ran 0 tests` and exited successfully. Treating that as a passing suite would have been a false green. I inspected the output, added `tests/__init__.py` and `tests/unit/__init__.py`, reran discovery, and confirmed that 11 tests executed. As the suite grew, integration and invariant test packages received their own markers. The final command reports 34+ executed tests (see the final test run), not zero.

This was a test-harness defect rather than a pricing-model defect. The correction and the original zero-test output are part of the development record; no test was removed or weakened to hide it.

