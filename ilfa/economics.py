"""Экономика: ожидаемый чек по поводам, прогноз кампании, точка безубыточности, LTV."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .model import Dataset
from .offers import TRIGGERS

# Допущения по умолчанию (меняются в интерфейсе). Себестоимости в выгрузке нет.
DEFAULTS = {
    "margin": 0.50,            # валовая маржа услуг
    "cost_message": 5.0,       # ₽ за сообщение (SMS / мессенджер)
    "cost_call": 150.0,        # ₽ за звонок: ~10 мин времени администратора
    "conv_message": 0.08,      # доп. конверсия в запись от сообщения
    "conv_call": 0.15,         # доп. конверсия от личного звонка
}


def visit_day_sums(ds: Dataset) -> pd.DataFrame:
    """Сумма услуг за день посещения + признаки, какие услуги были в этот день."""
    sv = ds.services
    tags = [c for c in sv.columns if sv[c].dtype == bool]
    day = sv.groupby(["id_пациента", "дата_визита"]).agg(сумма=("сумма", "sum"), **{t: (t, "any") for t in tags})
    return day.reset_index()


def expected_checks(ds: Dataset) -> pd.DataFrame:
    """Медианный чек целевой услуги по каждому поводу — на фактических данных клиники."""
    day = visit_day_sums(ds)
    # Имплантация — многоэтапная: берём медиану суммы всех «имплантных» услуг пациента.
    sv = ds.services
    implant_course = sv[sv["имплант"] | sv["наименование"].str.contains("формировател|костн|синус", case=False)]
    implant_course = implant_course.groupby("id_пациента")["сумма"].sum()
    rows = []
    for code, t in TRIGGERS.items():
        if t.check_tag == "own":
            value, basis = np.nan, "средний чек самого пациента"
        elif t.check_tag == "имплант":
            value, basis = implant_course[implant_course > 0].median(), "медиана курса имплантации на пациента"
        else:
            s = day.loc[day[t.check_tag], "сумма"]
            value, basis = s[s > 0].median(), f"медиана дня посещения с услугой «{t.check_tag}»"
        rows.append({"повод": code, "повод_название": t.title, "ожидаемый_чек": value, "основание_чека": basis})
    return pd.DataFrame(rows)


def campaign(offers: pd.DataFrame, ds: Dataset, params: dict | None = None,
             only_due: bool = True) -> pd.DataFrame:
    """Прогноз по каждому поводу: охват, затраты, выручка, маржа, ROI и точка безубыточности."""
    prm = {**DEFAULTS, **(params or {})}
    o = offers[offers["статус"].eq("К отправке")] if only_due else offers
    checks = expected_checks(ds).set_index("повод")["ожидаемый_чек"]
    own = ds.patients.set_index("id_пациента")["средний_чек"]
    o = o.assign(чек=o["повод"].map(checks))
    o["чек"] = o["чек"].fillna(o["id_пациента"].map(own))
    is_call = o["канал"].str.contains("Звонок|звонок")
    o["затраты"] = np.where(is_call, prm["cost_call"] + prm["cost_message"], prm["cost_message"])
    o["конверсия"] = np.where(is_call, prm["conv_call"], prm["conv_message"])
    g = o.groupby(["повод", "повод_название", "канал"]).agg(
        пациентов=("id_пациента", "size"), средний_чек=("чек", "mean"), затраты=("затраты", "sum"),
        конверсия=("конверсия", "mean"),
        ожидаемая_выручка=("чек", lambda s: float((s * o.loc[s.index, "конверсия"]).sum()))).reset_index()
    g["ожидаемых_записей"] = g["пациентов"] * g["конверсия"]
    g["маржинальная_прибыль"] = g["ожидаемая_выручка"] * prm["margin"] - g["затраты"]
    g["ROI"] = g["маржинальная_прибыль"] / g["затраты"].replace(0, np.nan)
    g["записей_для_окупаемости"] = np.ceil(g["затраты"] / (g["средний_чек"] * prm["margin"]))
    g["конверсия_безубыточности"] = g["записей_для_окупаемости"] / g["пациентов"]
    g["приоритет"] = g["повод"].map(lambda c: TRIGGERS[c].priority)
    return g.sort_values("приоритет").drop(columns="приоритет").reset_index(drop=True)


def breakeven_patients(cost: float, check: float, margin: float) -> int:
    """N_доп ≥ C / (чек × маржа) — формула из защиты пилота."""
    return int(math.ceil(cost / (check * margin)))


def ab_sample_size(p0: float, uplift: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Размер каждой группы A/B для обнаружения прироста доли p0 → p0+uplift (двусторонний z-тест)."""
    from statistics import NormalDist
    z_a, z_b = NormalDist().inv_cdf(1 - alpha / 2), NormalDist().inv_cdf(power)
    p1 = p0 + uplift
    pbar = (p0 + p1) / 2
    n = (z_a * math.sqrt(2 * pbar * (1 - pbar)) + z_b * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2 / uplift ** 2
    return int(math.ceil(n))


def ltv_by_visits(ds: Dataset) -> pd.DataFrame:
    p = ds.patients
    grp = pd.cut(p["карточек"], [0, 1, 3, 6, np.inf], labels=["1", "2–3", "4–6", "7+"])
    return p.groupby(grp, observed=True).agg(пациентов=("id_пациента", "size"), средний_LTV=("LTV", "mean"),
                                             медианный_LTV=("LTV", "median"), выручка=("LTV", "sum")).reset_index(names="визитов")


def revenue_at_risk(ds: Dataset) -> pd.DataFrame:
    """Исторический годовой LTV пациентов по статусам — сколько денег «уходит» вместе с ними."""
    p = ds.patients
    return p.groupby("статус").agg(пациентов=("id_пациента", "size"), LTV_сумма=("LTV", "sum"),
                                   LTV_средний=("LTV", "mean")).reset_index().sort_values("LTV_сумма", ascending=False)
