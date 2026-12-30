from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from workbench.demo import demo
from workbench.ui import show

show(demo())
