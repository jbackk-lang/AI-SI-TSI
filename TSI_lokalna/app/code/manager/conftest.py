"""Portable local defaults for the manager regression suite."""
import os
from pathlib import Path
adapter=Path(__file__).resolve().parents[1]/'tsi_core'/'manager_math.py'
if adapter.is_file():
    os.environ.setdefault('TSI_STORY_ADAPTER',str(adapter))
