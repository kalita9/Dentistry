"""Пакетный запуск без интерфейса: xls → профили → сегменты → поводы → файлы для администратора.

    python scripts/run_pipeline.py --raw anonymized --out out/ [--cutoff 2026-09-30]

Подходит для еженедельного запуска по расписанию (cron / Планировщик Windows).
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ilfa import CACHE, ingest  # noqa: E402
from ilfa import economics as E  # noqa: E402
from ilfa.model import build, pilot_hygiene  # noqa: E402
from ilfa.offers import build_offers, detect  # noqa: E402


def save(df, path):
    df.to_csv(path, index=False, sep=";", decimal=",", encoding="utf-8-sig", date_format="%d.%m.%Y")
    print(f"  {path}  ({len(df)} строк)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=Path, default=ROOT / "anonymized", help="папка с «Визит № N.xls»")
    ap.add_argument("--out", type=Path, default=ROOT / "out")
    ap.add_argument("--cutoff", default=None, help="дата расчёта, по умолчанию — последняя дата в выгрузке")
    a = ap.parse_args()

    visits, items, issues = ingest(a.raw, CACHE)
    ds = build(visits, items, cutoff=a.cutoff, issues=issues)
    trig = detect(ds)
    offers = build_offers(ds, trig)
    a.out.mkdir(parents=True, exist_ok=True)
    print(f"Карточек {len(ds.visits)}, пациентов {len(ds.patients)}, позиций {len(ds.items)}, замечаний {len(issues)}")
    save(ds.patients, a.out / "patients.csv")
    save(offers[offers["статус"].eq("К отправке")][[
        "фамилия", "имя", "повод_название", "канал", "тон_название", "срок", "текст", "обоснование", "id_пациента"
    ]].sort_values("срок"), a.out / "campaign_due.csv")
    save(trig, a.out / "all_triggers.csv")
    save(E.campaign(offers, ds), a.out / "campaign_economics.csv")
    save(pilot_hygiene(ds), a.out / "pilot_hygiene.csv")
    save(issues, a.out / "data_issues.csv")


if __name__ == "__main__":
    main()
