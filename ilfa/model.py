"""Модель данных: классификация позиций, профиль пациента, сегменты."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = ROOT / "data" / "service_catalog.csv"

# Признаки услуг, которые используются в сегментах и поводах для контакта.
TAGS: dict[str, str] = {
    "гигиена": r"профессиональная гигиена|детская гигиена|гигиена с брекет",
    "гигиена_брекеты": r"гигиена.*брекет",
    "имплант": r"установка имплантата|имплантат \"|расходная часть имплантации|коронка на имплантат|временная коронка на имплантате",
    "удаление_постоянного": r"удаление зуба сложное|атравматичное хирургическое удаление",
    "удаление_молочного": r"удаление .*молочного",
    "временная_пломба": r"временная пломба",
    "эндо_этап_1_2": r"(?:эндодонтическое лечение|перелечивание).*\b[12]-й этап",
    "эндо_этап_3": r"3-й этап",
    "пломбирование_канала": r"пломбировани.*корнев|пломбированиекорнев",
    "коронка_вкладка": r"коронк|вкладк|накладк|винир",
    "терапия": r"лечение .*кариес|кариеса|реставрац|клиновидн",
    "ортодонтия_коррекция": r"ортодонтическая коррекция|плановое посещение врача ортодонта|плановые приемы на системе|плановая коррекция элайнеров",
    "ортодонтия_финиш": r"снятие брекет|несъемный ретейнер|ретенционная каппа|фиксация ретейнера",
    "седация": r"седация|закись азота",
    "детская": r"детск|молочн|прикус|до 6 лет|с 6 до 12",
    "подростковая": r"\"постоянный\" прикус с 12 лет",
    "консультация": r"прием|приём|консультац|презентация плана|справка о санации|адаптационный",
    "диагностика_плана": r"компьютерная томография|кт |сканирование|ортодонтическая диагностика|функциональная диагностика|аксиограф|diagnocat|ортопантомограмма|рентген",
}
TREATMENT_CATEGORIES = {"Терапия и реставрация", "Эндодонтия", "Хирургия и имплантология",
                        "Ортопедия и протезирование", "Ортодонтия"}


def load_catalog(path: Path = CATALOG_PATH) -> pd.DataFrame:
    return pd.read_csv(path)


def classify(items: pd.DataFrame, catalog: pd.DataFrame) -> pd.DataFrame:
    """Проставляет вид позиции, категорию и признаки по справочнику услуг."""
    out = items.merge(catalog, on="наименование", how="left")
    unknown = out["категория"].isna()
    out.loc[unknown & out["наименование"].eq(""), ["вид_позиции", "категория"]] = ["требует классификации", "Без наименования"]
    out.loc[unknown & out["наименование"].ne(""), ["вид_позиции", "категория"]] = ["требует классификации", "Новая позиция"]
    name = out["наименование"].str.lower()
    is_service = out["вид_позиции"].eq("услуга")
    for tag, pattern in TAGS.items():
        out[tag] = is_service & name.str.contains(pattern, regex=True)
    out["лечение"] = is_service & out["категория"].isin(TREATMENT_CATEGORIES)
    return out


@dataclass
class Dataset:
    visits: pd.DataFrame
    items: pd.DataFrame          # все позиции с классификацией
    services: pd.DataFrame       # только позиции вида «услуга»
    patients: pd.DataFrame
    cutoff: pd.Timestamp
    issues: pd.DataFrame = field(default_factory=pd.DataFrame)
    p75_ltv: float = 0.0


def short_doctor(fio: str) -> str:
    parts = str(fio).split()
    if len(parts) >= 2:
        return parts[0] + " " + "".join(p[0] + "." for p in parts[1:3])
    return str(fio)


def build(visits: pd.DataFrame, items: pd.DataFrame, catalog: pd.DataFrame | None = None,
          cutoff=None, issues: pd.DataFrame | None = None) -> Dataset:
    catalog = load_catalog() if catalog is None else catalog
    v = visits.copy()
    v["дата_визита"] = pd.to_datetime(v["дата_визита"])
    cutoff = pd.Timestamp(cutoff) if cutoff is not None else v["дата_визита"].max()
    v = v[v["дата_визита"] <= cutoff]
    it = items.merge(v[["id_визита", "id_пациента", "дата_визита"]], on="id_визита", how="inner")
    it = classify(it, catalog)
    sv = it[it["вид_позиции"].eq("услуга")].copy()

    v["сумма_услуг"] = v["id_визита"].map(sv.groupby("id_визита")["сумма"].sum()).fillna(0.0)
    v["сумма_всех_позиций"] = v["id_визита"].map(it.groupby("id_визита")["сумма"].sum()).fillna(0.0)

    g = v.groupby("id_пациента")
    p = g.agg(фамилия=("фамилия", "first"), имя=("имя", "first"), отчество=("отчество", "first"),
              первый_визит=("дата_визита", "min"), последний_визит=("дата_визита", "max"),
              карточек=("id_визита", "nunique"), дней_посещения=("дата_визита", "nunique"),
              LTV=("сумма_услуг", "sum"), сумма_всех_позиций=("сумма_всех_позиций", "sum"))
    sex = v[v["пол"].ne("")].groupby("id_пациента")["пол"].agg(lambda s: s.mode().iat[0])
    p["пол"] = sex.reindex(p.index).fillna("")
    p["месяцев_с_визитами"] = g["дата_визита"].apply(lambda d: d.dt.to_period("M").nunique())
    p["пауза_дней"] = (cutoff - p["последний_визит"]).dt.days
    p["средний_чек"] = p["LTV"] / p["дней_посещения"]

    tag_cols = list(TAGS) + ["лечение"]
    flags = sv.groupby("id_пациента")[tag_cols].any()
    p = p.join(flags.add_prefix("был_")).fillna({f"был_{t}": False for t in tag_cols})
    for t in tag_cols:
        p[f"был_{t}"] = p[f"был_{t}"].astype(bool)
    cats = (sv.groupby(["id_пациента", "категория"])["id_визита"].nunique().reset_index()
              .sort_values(["id_пациента", "id_визита", "категория"], ascending=[True, False, True]))
    p["основные_категории"] = cats.groupby("id_пациента")["категория"].apply(lambda s: " | ".join(s.head(3)))
    p["основные_категории"] = p["основные_категории"].fillna("—")
    # Ребёнок: большинство услуг — детские (молочные зубы, детский прикус и т. п.).
    child_share = sv.groupby("id_пациента")["детская"].mean()
    p["ребёнок"] = child_share.reindex(p.index).fillna(0).ge(0.5)
    p["лечащий_врач"] = (sv.sort_values("дата_визита").groupby("id_пациента")["врач"]
                         .agg(lambda s: s[s.ne("")].mode().iat[0] if s.ne("").any() else ""))
    p["лечащий_врач"] = p["лечащий_врач"].fillna("")

    p75 = float(p["LTV"].quantile(0.75))
    p = p.join(segments(p, sv, cutoff, p75))
    p["статус"] = lifecycle(p)
    p = p.reset_index()
    return Dataset(visits=v, items=it, services=sv, patients=p, cutoff=cutoff,
                   issues=issues if issues is not None else pd.DataFrame(), p75_ltv=p75)


def unfinished_on_last_day(sv: pd.DataFrame, last_day: pd.Series) -> pd.Series:
    """Временная пломба или 1–2-й этап эндо в последний день без 3-го этапа / пломбирования каналов."""
    last = sv[sv["дата_визита"].eq(sv["id_пациента"].map(last_day))]
    day = last.groupby("id_пациента")[["временная_пломба", "эндо_этап_1_2", "эндо_этап_3", "пломбирование_канала"]].any()
    flag = (day["временная_пломба"] | day["эндо_этап_1_2"]) & ~day["эндо_этап_3"] & ~day["пломбирование_канала"]
    return flag.reindex(last_day.index).fillna(False).astype(bool)


def segments(p: pd.DataFrame, sv: pd.DataFrame, cutoff, p75: float) -> pd.DataFrame:
    """Три сегмента из ТЗ (правила совпадают с ilfa_segments.xlsx)."""
    s = pd.DataFrame(index=p.index)
    s["seg_регулярные_дорогие"] = p["месяцев_с_визитами"].ge(3) & p["LTV"].ge(p75) & p["пауза_дней"].le(90)
    s["seg_один_визит"] = p["карточек"].eq(1) & p["пауза_дней"].ge(90)
    s["незавершённое_в_последний_день"] = unfinished_on_last_day(sv, p["последний_визит"])
    s["seg_незавершённое"] = s["незавершённое_в_последний_день"] & p["пауза_дней"].ge(90)
    return s


def lifecycle(p: pd.DataFrame) -> pd.Series:
    """Статус жизненного цикла — покрывает всю базу, в отличие от трёх сегментов."""
    conditions = [
        p["пауза_дней"].lt(90) & p["дней_посещения"].eq(1),
        p["пауза_дней"].lt(90),
        p["дней_посещения"].eq(1),
        p["пауза_дней"].lt(180),
    ]
    choices = ["Новый", "Активный", "Разовый (пропал)", "Под угрозой ухода"]
    return pd.Series(np.select(conditions, choices, default="Ушедший (180+ дн.)"), index=p.index)


def pilot_hygiene(ds: Dataset) -> pd.DataFrame:
    """Пилот аналитиков: сегмент «Один визит» ∩ гигиена. Волна 1 — пауза ≥ 180 дней."""
    p = ds.patients
    base = p[p["seg_один_визит"] & p["id_пациента"].isin(ds.services.loc[ds.services["категория"].eq("Гигиена и профилактика"), "id_пациента"])].copy()
    base["волна"] = np.where(base["пауза_дней"].ge(180), "Волна 1 (≥180 дн.)", "Волна 2 (90–179 дн.)")
    hyg = ds.services[ds.services["гигиена"]].groupby("id_пациента")["наименование"].agg(" | ".join)
    base["услуги_гигиены"] = base["id_пациента"].map(hyg).fillna("")
    low = base["услуги_гигиены"].str.lower()
    base["шаблон"] = np.select([low.str.contains("брекет"), low.str.contains("с 12 лет"),
                                low.str.contains(r"прикус|детская гигиена")],
                               ["Брекет-система", "Подростковый", "Детский до 12 лет"], "Взрослый")
    return base
