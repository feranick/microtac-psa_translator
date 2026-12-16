"""Checkout entry point. The pilot installer packages the same implementation directly."""
import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "psa_translator/flex_link.py"), run_name="__main__")
