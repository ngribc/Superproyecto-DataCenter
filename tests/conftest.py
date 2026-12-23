"""Asegura que la raiz del repo y ml-engine/ esten en sys.path para importar."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_ROOT / "ml-engine"))
