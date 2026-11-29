"""Ильфа: маркетинговый сервис поверх архива карточек визитов."""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from .etl import load_folder
from .model import Dataset, build

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW = Path(os.environ.get("ILFA_RAW_DIR", ROOT / "anonymized"))
CACHE = ROOT / "data" / "processed"


def ingest(raw_dir: Path = DEFAULT_RAW, cache: Path = CACHE) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """xls → parquet. Повторный запуск перечитывает архив целиком (8 652 файла ≈ 3–4 с)."""
    visits, items, issues = load_folder(raw_dir)
    cache.mkdir(parents=True, exist_ok=True)
    visits.to_parquet(cache / "visits.parquet", index=False)
    items.to_parquet(cache / "items.parquet", index=False)
    issues.to_parquet(cache / "issues.parquet", index=False)
    return visits, items, issues


def load_dataset(raw_dir: Path = DEFAULT_RAW, cache: Path = CACHE, refresh: bool = False, cutoff=None) -> Dataset:
    if refresh or not (cache / "visits.parquet").exists():
        visits, items, issues = ingest(raw_dir, cache)
    else:
        visits = pd.read_parquet(cache / "visits.parquet")
        items = pd.read_parquet(cache / "items.parquet")
        issues = pd.read_parquet(cache / "issues.parquet")
    return build(visits, items, cutoff=cutoff, issues=issues)
