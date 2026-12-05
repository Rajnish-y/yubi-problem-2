"""Cross-platform launcher; no package installation or PYTHONPATH setup required."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from valusure.cli import main

raise SystemExit(main())

