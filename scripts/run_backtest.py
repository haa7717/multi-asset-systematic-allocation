"""python scripts/run_backtest.py [원자료 zip 경로]"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas.pipeline import main  # noqa: E402

info = main(ROOT, sys.argv[1] if len(sys.argv) > 1 else ROOT / "data_private/multi_asset_raw_data.zip")[0]
print("판단:", info["criteria"]["verdict"], "| 마지막 가격:", info["last_price"])
