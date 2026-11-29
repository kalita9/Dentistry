"""Аналитические срезы для дашборда (методика совпадает с ilfa_analytics/analysis.py)."""
from __future__ import annotations

import pandas as pd

from .model import Dataset


def monthly(ds: Dataset) -> pd.DataFrame:
    v = ds.visits.assign(месяц=ds.visits["дата_визита"].dt.to_period("M").dt.to_timestamp())
    m = v.groupby("месяц").agg(визитов=("id_визита", "size"), пациентов=("id_пациента", "nunique"),
                               выручка=("сумма_услуг", "sum")).reset_index()
    first = ds.patients.set_index("id_пациента")["первый_визит"].dt.to_period("M").dt.to_timestamp()
    m["новых_пациентов"] = m["месяц"].map(first.value_counts()).fillna(0).astype(int)
    m["выручка_на_визит"] = m["выручка"] / m["визитов"]
    return m


def by_category(ds: Dataset) -> pd.DataFrame:
    s = ds.services
    t = s.groupby("категория").agg(выручка=("сумма", "sum"), пациентов=("id_пациента", "nunique"),
                                   визитов=("id_визита", "nunique")).sort_values("выручка", ascending=False)
    t["доля"] = t["выручка"] / t["выручка"].sum()
    t["выручка_на_пациента"] = t["выручка"] / t["пациентов"]
    return t.reset_index()


def top_services(ds: Dataset, n: int = 15) -> pd.DataFrame:
    s = ds.services
    t = s.groupby(["наименование", "категория"]).agg(выручка=("сумма", "sum"), единиц=("количество", "sum"),
                                                     пациентов=("id_пациента", "nunique")).reset_index()
    t["доля"] = t["выручка"] / s["сумма"].sum()
    return t.sort_values("выручка", ascending=False).head(n)


def return_rate(ds: Dataset, window: int = 90) -> dict:
    """Доля вернувшихся в течение window дней после первого дня посещения (полное окно наблюдения)."""
    days = ds.visits[["id_пациента", "дата_визита"]].drop_duplicates().sort_values(["id_пациента", "дата_визита"])
    days["след"] = days.groupby("id_пациента")["дата_визита"].shift(-1)
    first = days.drop_duplicates("id_пациента")
    first = first[first["дата_визита"] <= ds.cutoff - pd.Timedelta(days=window)]
    gap = (first["след"] - first["дата_визита"]).dt.days
    back = gap.le(window)
    return {"когорта": len(first), "вернулись": int(back.sum()), "доля": back.mean(),
            "медиана_дней": float(gap[back].median())}


def weekday_load(ds: Dataset) -> pd.DataFrame:
    names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    v = ds.visits.assign(день=ds.visits["дата_визита"].dt.dayofweek)
    t = v.groupby("день").agg(визитов=("id_визита", "size"), выручка=("сумма_услуг", "sum")).reindex(range(7), fill_value=0)
    t.index = names
    return t.reset_index(names="день_недели")


def doctors(ds: Dataset) -> pd.DataFrame:
    s = ds.services[ds.services["врач"].ne("")]
    return (s.groupby("врач").agg(выручка=("сумма", "sum"), пациентов=("id_пациента", "nunique"),
                                  визитов=("id_визита", "nunique")).sort_values("выручка", ascending=False).reset_index())
