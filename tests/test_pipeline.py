import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ilfa import economics as E  # noqa: E402
from ilfa.etl import patient_key  # noqa: E402
from ilfa.model import build, pilot_hygiene  # noqa: E402
from ilfa.offers import build_offers, detect  # noqa: E402

RAW = ROOT / "anonymized"


def make(visits, items):
    v = pd.DataFrame(visits, columns=["id_визита", "дата_визита", "id_пациента", "фамилия", "имя", "отчество", "пол"])
    for col in ["склад", "телефон", "контрагент", "автор", "комментарий"]:
        v[col] = ""
    v["исходный_файл"] = "Визит № " + v["id_визита"] + ".xls"
    v["число_позиций"] = 0
    i = pd.DataFrame(items, columns=["id_визита", "наименование", "врач", "сумма"])
    i["номер_позиции"] = i.groupby("id_визита").cumcount() + 1
    i["количество"] = 1.0
    i["цена"] = i["сумма"]
    i["строка_excel"] = 12 + i["номер_позиции"]
    return v, i


@pytest.fixture
def toy():
    visits = [
        ("1", "2026-01-10", "a", "Иванова", "Анна", "", "Ж"),       # только гигиена
        ("2", "2026-03-01", "b", "Петров", "Пётр", "", "М"),       # временная пломба
        ("3", "2026-02-01", "c", "Сидорова", "Маша", "", "Ж"),     # ребёнок
        ("4", "2026-09-25", "d", "Орлов", "Олег", "", "М"),        # недавний визит
    ]
    items = [
        ("1", "Профессиональная гигиена полости рта и зубов 1-я категория сложности (полный комплекс, включая Optragate)", "Врач Один Первый", 9000),
        ("2", "Временная пломба // Терапия", "Врач Два Второй", 800),
        ("3", "Лечение кариеса молочного зуба средней степени (с анест и кофер)", "Врач Три Третий", 6000),
        ("4", "Прием (осмотр, консультация) врача-стоматолога первичный", "Врач Два Второй", 1000),
    ]
    v, i = make(visits, items)
    return build(v, i, cutoff="2026-09-30")


def test_patient_key_normalizes_case_and_yo():
    assert patient_key("Ёлкин", "Пётр", "") == patient_key("елкин ", "пётр", "")
    assert patient_key("А", "Б", "") != patient_key("А", "В", "")


def test_triggers_on_toy(toy):
    offers = build_offers(toy).set_index("id_пациента")
    assert offers.loc["a", "повод"] == "hygiene_caries"
    assert offers.loc["b", "повод"] == "unfinished"
    assert offers.loc["c", "тон"] == "parent"
    assert offers.loc["d", "статус"].startswith("Не беспокоить")
    assert "Анна" in offers.loc["a", "текст"]
    assert offers.loc["b", "канал"] == "Звонок администратора"


def test_every_patient_gets_one_primary_offer(toy):
    assert build_offers(toy)["id_пациента"].is_unique
    assert set(detect(toy)["id_пациента"]) == set(toy.patients["id_пациента"])


def test_breakeven_matches_pilot_defense():
    # «при бюджете 10 000 ₽ — 3 пациента, при 25 000 ₽ — 6» (ilfa_pilot_defense.docx)
    assert E.breakeven_patients(10_000, 9_000, 0.5) == 3
    assert E.breakeven_patients(25_000, 9_000, 0.5) == 6


@pytest.mark.skipif(not RAW.exists(), reason="нет исходного архива .xls")
def test_reconciles_with_analysts():
    from ilfa import load_dataset
    ds = load_dataset(refresh=True)
    p = ds.patients
    assert (len(ds.visits), len(p), len(ds.items)) == (8652, 1918, 12669)
    assert round(p["LTV"].mean()) == 67078 and p["LTV"].median() == 15000
    assert ds.p75_ltv == 71687.5
    assert (p["seg_регулярные_дорогие"].sum(), p["seg_один_визит"].sum(), p["seg_незавершённое"].sum()) == (320, 570, 11)
    pilot = pilot_hygiene(ds)
    assert len(pilot) == 112 and pilot["волна"].str.startswith("Волна 1").sum() == 78
    assert pilot["шаблон"].value_counts().to_dict() == {"Взрослый": 68, "Детский до 12 лет": 35,
                                                         "Подростковый": 7, "Брекет-система": 2}
