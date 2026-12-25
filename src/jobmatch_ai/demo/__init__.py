"""The portfolio demonstration: a synthetic dataset, and a recorded walkthrough of every
intelligent feature on that data (docs/demo-mode.md).

  python -m jobmatch_ai.demo seed              load the made-up jobs (source "demo")
  python -m jobmatch_ai.demo record ...        record the walkthrough (scripted model)
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE / "dataset.json"
WALKTHROUGH = HERE / "walkthrough.json"
SOURCE = "demo"
