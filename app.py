"""Ильфа · Маркетинг, который помнит каждого пациента — MVP.

Запуск:  streamlit run app.py
Данные:  папка с «Визит № *.xls» (по умолчанию ./anonymized, либо переменная ILFA_RAW_DIR).
"""
from __future__ import annotations

import os
from ilfa.demo import demo_tables
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ilfa import CACHE, DEFAULT_RAW, ingest
from ilfa import analytics as A
from ilfa import economics as E
from ilfa.model import build, pilot_hygiene, short_doctor
from ilfa.offers import TONES, TRIGGERS, build_offers, detect

st.set_page_config(page_title="Ильфа · CRM-маркетинг", page_icon="🦷", layout="wide")

TEAL, BLUE, GRAY = "#087C72", "#27578A", "#8A9AA5"
SEG_RULES = {
    "seg_регулярные_дорогие": ("Регулярные с высокими расходами",
                               "Визиты в ≥ 3 разных месяцах, сумма услуг ≥ P75 базы, последний визит ≤ 90 дн. назад"),
    "seg_один_визит": ("Один визит и долгая пауза", "Ровно одна карточка визита, с визита прошло ≥ 90 дн."),
    "seg_незавершённое": ("Возможное незавершённое лечение",
                          "Пауза ≥ 90 дн., в последний день — временная пломба или 1–2-й этап эндо без завершения"),
}


def rub(x: float) -> str:
    if pd.isna(x):
        return "—"
    if abs(x) >= 1e6:
        return f"{x / 1e6:,.1f} млн ₽".replace(",", " ").replace(".", ",")
    return f"{x:,.0f} ₽".replace(",", " ")


def pct(x: float) -> str:
    return f"{x * 100:.1f}%".replace(".", ",")


def to_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, sep=";", decimal=",", date_format="%d.%m.%Y").encode("utf-8-sig")


# ------------------------------------------------------------------ данные

@st.cache_data(show_spinner="Читаю архив карточек…")
def raw_tables(raw_dir: str, token: int):
    if raw_dir == 'demo' and demo_mode:
        return demo_tables()
    cache = CACHE
    if token or not (cache / "visits.parquet").exists():
        return ingest(Path(raw_dir), cache)
    return (pd.read_parquet(cache / "visits.parquet"), pd.read_parquet(cache / "items.parquet"),
            pd.read_parquet(cache / "issues.parquet"))


@st.cache_resource(show_spinner="Строю профили пациентов и поводы…")
def dataset(raw_dir: str, token: int, cutoff: date):
    v, i, q = raw_tables(raw_dir, token)
    ds = build(v, i, cutoff=pd.Timestamp(cutoff), issues=q)
    trig = detect(ds)
    offers = build_offers(ds, trig)
    return ds, trig, offers


demo_mode = not (DEFAULT_RAW.is_dir() or (CACHE / 'visits.parquet').exists()) and 'ILFA_RAW_DIR' not in os.environ

with st.sidebar:
    st.markdown("## 🦷 Ильфа")
    st.caption("Маркетинг, который помнит каждого пациента")
    if demo_mode:
        raw_dir = 'demo'
        st.session_state.token = 0
        st.info('Демо для жюри. Все пациенты и визиты вымышлены.')
    else:
        raw_dir = st.text_input("Папка с выгрузкой .xls", str(DEFAULT_RAW))
        if "token" not in st.session_state:
            st.session_state.token = 0
        uploaded = st.file_uploader("Добавить новые карточки «Визит № N.xls»", type=["xls"], accept_multiple_files=True)
        if uploaded and st.button(f"Загрузить {len(uploaded)} файл(ов) и пересчитать", width="stretch"):
            Path(raw_dir).mkdir(parents=True, exist_ok=True)
            for f in uploaded:
                (Path(raw_dir) / Path(f.name).name).write_bytes(f.getbuffer())
            st.session_state.token += 1
            st.cache_resource.clear()
        if st.button("Перечитать архив", width="stretch"):
            st.session_state.token += 1
            st.cache_resource.clear()

    try:
        v0, _, _ = raw_tables(raw_dir, st.session_state.token)
    except FileNotFoundError as exc:
        st.error(str(exc))
        st.stop()
    max_day = v0["дата_визита"].max().date()
    cutoff = max_day if demo_mode else st.date_input("Дата расчёта", max_day, min_value=v0["дата_визита"].min().date(), max_value=max_day,
                           help="«Сегодня» для расчёта пауз и сроков. По умолчанию — последняя дата в выгрузке.")

ds, triggers, offers = dataset(raw_dir, st.session_state.token, cutoff)
P = ds.patients

st.title("Ильфа · маркетинг, который помнит каждого пациента")
st.caption(f"Выгрузка {ds.visits['дата_визита'].min():%d.%m.%Y} – {ds.cutoff:%d.%m.%Y} · "
           f"{len(ds.visits):,} карточек · {len(P):,} пациентов · {len(ds.items):,} позиций".replace(",", " "))

tabs = st.tabs(["📊 Обзор", "🧩 Сегменты", "👤 Пациент", "✉️ Рассылки", "💰 Экономика", "🧪 Качество данных"])

# ------------------------------------------------------------------ обзор
with tabs[0]:
    rr = A.return_rate(ds, 90)
    c = st.columns(5)
    c[0].metric("Выручка за услуги", rub(ds.services["сумма"].sum()))
    c[1].metric("Пациентов", f"{len(P):,}".replace(",", " "))
    c[2].metric("LTV средний / медиана", rub(P["LTV"].mean()), f"медиана {rub(P['LTV'].median())}", delta_color="off")
    c[3].metric("Вернулись за 90 дн.", pct(rr["доля"]), f"{rr['вернулись']} из {rr['когорта']}", delta_color="off")
    c[4].metric("Пришли 1 раз", pct((P["карточек"] == 1).mean()), f"{(P['карточек'] == 1).sum()} пациентов", delta_color="off")

    m = A.monthly(ds)
    fig = go.Figure()
    fig.add_bar(x=m["месяц"], y=m["выручка"] / 1e6, name="Выручка, млн ₽", marker_color="#96CBC5")
    fig.add_scatter(x=m["месяц"], y=m["визитов"], name="Визиты", yaxis="y2", line=dict(color=BLUE, width=3))
    fig.add_scatter(x=m["месяц"], y=m["новых_пациентов"], name="Новые пациенты", yaxis="y2",
                    line=dict(color=TEAL, dash="dot"))
    fig.update_layout(title="Сезонность: выручка, визиты и новые пациенты по месяцам", height=380,
                      yaxis=dict(title="млн ₽"), yaxis2=dict(overlaying="y", side="right", title="шт."),
                      legend=dict(orientation="h", y=-0.15), margin=dict(t=50, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("Выгрузка охватывает один год — для устойчивых выводов о сезонности нужна история за 2–3 года.")

    a, b = st.columns(2)
    cat = A.by_category(ds)
    fig = px.bar(cat.iloc[::-1], x="выручка", y="категория", orientation="h", text=cat.iloc[::-1]["доля"].map(pct),
                 title="Самые прибыльные направления", color_discrete_sequence=[TEAL])
    fig.update_layout(height=420, xaxis_title="₽", yaxis_title="", margin=dict(t=50))
    a.plotly_chart(fig, width="stretch")
    lt = E.ltv_by_visits(ds)
    fig = px.bar(lt, x="визитов", y=["средний_LTV", "медианный_LTV"], barmode="group",
                 title="LTV растёт с числом визитов", color_discrete_sequence=[BLUE, TEAL],
                 labels={"value": "₽", "визитов": "визитов за год", "variable": ""})
    fig.update_layout(height=420, margin=dict(t=50), legend=dict(orientation="h", y=-0.2))
    b.plotly_chart(fig, width="stretch")

    st.subheader("Топ-15 услуг по выручке")
    top = A.top_services(ds)
    st.dataframe(top.assign(доля=top["доля"].map(pct), выручка=top["выручка"].map(rub)),
                 hide_index=True, width="stretch")
    a, b = st.columns(2)
    wd = A.weekday_load(ds)
    a.plotly_chart(px.bar(wd, x="день_недели", y="визитов", title="Нагрузка по дням недели",
                          color_discrete_sequence=[GRAY]).update_layout(height=320), width="stretch")
    risk = E.revenue_at_risk(ds)
    b.plotly_chart(px.bar(risk, x="статус", y="LTV_сумма", text=risk["пациентов"].astype(str) + " пац.",
                          title="Годовая выручка по статусам пациентов", color_discrete_sequence=[BLUE])
                   .update_layout(height=320, yaxis_title="₽", xaxis_title=""), width="stretch")

# ------------------------------------------------------------------ сегменты
with tabs[1]:
    st.subheader("Сегменты из задания")
    cols = st.columns(3)
    for col, (key, (title, rule)) in zip(cols, SEG_RULES.items()):
        sub = P[P[key]]
        col.metric(title, f"{len(sub)} пац.", f"{pct(len(sub) / len(P))} базы · LTV {rub(sub['LTV'].sum())}",
                   delta_color="off")
        col.caption(rule)
    st.caption(f"P75 годового LTV = {rub(ds.p75_ltv)}. Хотя бы в одном сегменте — "
               f"{(P[list(SEG_RULES)].any(axis=1)).sum()} пациентов.")

    st.subheader("Жизненный цикл — вся база")
    order = ["Новый", "Активный", "Под угрозой ухода", "Ушедший (180+ дн.)", "Разовый (пропал)"]
    lc = P.groupby("статус").agg(пациентов=("id_пациента", "size"), LTV=("LTV", "sum"),
                                 пауза_медиана=("пауза_дней", "median")).reindex(order).reset_index()
    a, b = st.columns([2, 3])
    a.dataframe(lc.assign(LTV=lc["LTV"].map(rub)), hide_index=True, width="stretch")
    a.caption("Новый: 1 день посещения, < 90 дн. · Активный: был < 90 дн. назад · Под угрозой: 90–179 дн. · "
              "Ушедший: 180+ дн. · Разовый: 1 день посещения, ≥ 90 дн.")
    fig = px.scatter(P, x="пауза_дней", y="LTV", color="статус", log_y=True, opacity=.6, height=380,
                     hover_data=["фамилия", "имя", "карточек"], title="Пауза × ценность пациента",
                     category_orders={"статус": order})
    b.plotly_chart(fig, width="stretch")

    st.subheader("Список пациентов")
    f1, f2, f3 = st.columns(3)
    seg_pick = f1.multiselect("Сегмент", [v[0] for v in SEG_RULES.values()])
    st_pick = f2.multiselect("Статус", order)
    cat_pick = f3.multiselect("Направление в истории", sorted(ds.services["категория"].unique()))
    view = P.copy()
    for key, (title, _) in SEG_RULES.items():
        if title in seg_pick:
            view = view[view[key]]
    if st_pick:
        view = view[view["статус"].isin(st_pick)]
    if cat_pick:
        view = view[view["id_пациента"].isin(ds.services.loc[ds.services["категория"].isin(cat_pick), "id_пациента"])]
    show = ["фамилия", "имя", "пол", "статус", "карточек", "первый_визит", "последний_визит", "пауза_дней", "LTV",
            "основные_категории", "лечащий_врач", "id_пациента"]
    st.dataframe(view[show].sort_values("LTV", ascending=False), hide_index=True, width="stretch", height=360)
    st.download_button(f"Скачать {len(view)} пациентов (CSV)", to_csv(view[show]), "ilfa_patients.csv")

# ------------------------------------------------------------------ пациент
with tabs[2]:
    by_ltv = P.sort_values("LTV", ascending=False)
    labels = (by_ltv["фамилия"] + " " + by_ltv["имя"] + " · LTV " + by_ltv["LTV"].map(rub) + " · " + by_ltv["статус"])
    label_to_idx = dict(zip(labels, by_ltv.index))
    pick = st.selectbox("Найти пациента (по фамилии или имени)", list(labels))
    p = P.loc[label_to_idx[pick]]
    pid = p["id_пациента"]
    c = st.columns(5)
    c[0].metric("Годовой LTV", rub(p["LTV"]))
    c[1].metric("Визитов / дней", f"{p['карточек']} / {p['дней_посещения']}")
    c[2].metric("Последний визит", f"{p['последний_визит']:%d.%m.%Y}", f"{p['пауза_дней']} дн. назад", delta_color="off")
    c[3].metric("Статус", p["статус"])
    c[4].metric("Лечащий врач", short_doctor(p["лечащий_врач"]) or "—")
    segs = [t for k, (t, _) in SEG_RULES.items() if p[k]]
    st.caption("Сегменты: " + (", ".join(segs) if segs else "—") + " · Пол: " + (p["пол"] or "не указан")
               + (" · 👶 ребёнок" if p["ребёнок"] else "") + (" · седация в истории" if p["был_седация"] else ""))

    a, b = st.columns([3, 2])
    with a:
        st.markdown("#### История лечения")
        hist = ds.items[ds.items["id_пациента"].eq(pid)].sort_values(["дата_визита", "id_визита", "номер_позиции"])
        visits = ds.visits[ds.visits["id_пациента"].eq(pid)].sort_values("дата_визита")
        for _, vv in visits.iloc[::-1].iterrows():
            rows = hist[hist["id_визита"].eq(vv["id_визита"])]
            head = f"**{vv['дата_визита']:%d.%m.%Y}** · визит № {vv['id_визита']} · {rub(vv['сумма_услуг'])}"
            with st.expander(head, expanded=False):
                if vv["комментарий"]:
                    st.caption("Комментарий: " + vv["комментарий"])
                if len(rows):
                    st.dataframe(rows[["наименование", "категория", "врач", "количество", "сумма"]],
                                 hide_index=True, width="stretch")
                else:
                    st.caption("Карточка без позиций")
    with b:
        st.markdown("#### Поводы для контакта")
        my = triggers[triggers["id_пациента"].eq(pid)].sort_values("приоритет")
        for _, t in my.iterrows():
            tr = TRIGGERS[t["повод"]]
            st.markdown(f"**{tr.title}** — {t['статус'].lower()}, срок {t['срок']:%d.%m.%Y}  \n"
                        f"<small>{tr.why}. Событие: {t['услуга_события']} ({t['дата_события']:%d.%m.%Y})</small>",
                        unsafe_allow_html=True)
        o = offers[offers["id_пациента"].eq(pid)]
        if len(o):
            o = o.iloc[0]
            st.markdown("#### Персональное предложение")
            st.info(f"**{o['повод_название']}** · тон: {o['тон_название']} · канал: {o['канал']}")
            st.text_area("Текст (можно отредактировать перед отправкой)", o["текст"], height=230)

# ------------------------------------------------------------------ рассылки
with tabs[3]:
    st.markdown("Для каждого пациента выбран **главный повод** (по клиническому приоритету), "
                "**тон** по профилю и **канал**. Список готов к выгрузке в МИС / сервис рассылок.")
    f1, f2, f3, f4 = st.columns(4)
    status_pick = f1.multiselect("Статус", ["К отправке", "Запланировано", "Не беспокоить (недавний визит)"],
                                 ["К отправке"])
    trig_pick = f2.multiselect("Повод", [t.title for t in TRIGGERS.values()])
    tone_pick = f3.multiselect("Тон", [v[0] for v in TONES.values()])
    chan_pick = f4.multiselect("Канал", sorted(offers["канал"].unique()))
    view = offers[offers["статус"].isin(status_pick)] if status_pick else offers
    if trig_pick:
        view = view[view["повод_название"].isin(trig_pick)]
    if tone_pick:
        view = view[view["тон_название"].isin(tone_pick)]
    if chan_pick:
        view = view[view["канал"].isin(chan_pick)]

    summary = (view.groupby(["повод_название", "канал"]).agg(пациентов=("id_пациента", "size"),
                                                             LTV=("LTV", "sum")).reset_index()
               .sort_values("пациентов", ascending=False))
    a, b = st.columns([2, 3])
    a.dataframe(summary.assign(LTV=summary["LTV"].map(rub)), hide_index=True, width="stretch")
    plan = triggers[triggers["статус"].eq("Запланировано")]
    plan = plan.assign(месяц=plan["срок"].dt.to_period("M").dt.to_timestamp())
    cal = plan.groupby(["месяц", "повод"]).size().reset_index(name="поводов")
    cal["повод"] = cal["повод"].map(lambda c: TRIGGERS[c].title)
    b.plotly_chart(px.bar(cal, x="месяц", y="поводов", color="повод", title="Календарь будущих поводов")
                   .update_layout(height=330, legend=dict(font=dict(size=9))), width="stretch")

    cols = ["фамилия", "имя", "повод_название", "канал", "тон_название", "срок", "дата_события", "услуга_события",
            "врач_события", "LTV", "текст", "обоснование", "id_пациента"]
    st.dataframe(view[cols].sort_values(["срок"]), hide_index=True, width="stretch", height=380,
                 column_config={"текст": st.column_config.TextColumn(width="large")})
    st.download_button(f"⬇️ Выгрузить {len(view)} сообщений для администратора (CSV)", to_csv(view[cols]),
                       f"ilfa_campaign_{ds.cutoff:%Y%m%d}.csv", type="primary")

# ------------------------------------------------------------------ экономика
with tabs[4]:
    st.markdown("Прогноз по поводам «к отправке». Ожидаемый чек — **медиана фактических чеков клиники** по целевой "
                "услуге. Конверсия и маржа — **допущения**, проверяются A/B-пилотом.")
    c = st.columns(5)
    prm = {
        "margin": c[0].slider("Валовая маржа", 0.2, 0.8, E.DEFAULTS["margin"], 0.05),
        "conv_message": c[1].slider("Доп. конверсия: сообщение", 0.01, 0.30, E.DEFAULTS["conv_message"], 0.01),
        "conv_call": c[2].slider("Доп. конверсия: звонок", 0.01, 0.40, E.DEFAULTS["conv_call"], 0.01),
        "cost_message": c[3].number_input("₽ за сообщение", 0.0, 100.0, E.DEFAULTS["cost_message"], 1.0),
        "cost_call": c[4].number_input("₽ за звонок (время админа)", 0.0, 1000.0, E.DEFAULTS["cost_call"], 10.0),
    }
    fixed = st.number_input("Постоянные затраты на запуск программы, ₽ (внедрение, обучение, сервис рассылок)",
                            0, 2_000_000, 150_000, 10_000)
    camp = E.campaign(offers, ds, prm)
    tot = camp[["пациентов", "затраты", "ожидаемая_выручка", "ожидаемых_записей"]].sum()
    profit = tot["ожидаемая_выручка"] * prm["margin"] - tot["затраты"] - fixed
    k = st.columns(5)
    k[0].metric("Адресатов сейчас", int(tot["пациентов"]))
    k[1].metric("Ожидаемых записей", f"{tot['ожидаемых_записей']:.0f}")
    k[2].metric("Доп. выручка", rub(tot["ожидаемая_выручка"]))
    k[3].metric("Затраты (перем. + пост.)", rub(tot["затраты"] + fixed))
    k[4].metric("Маржинальная прибыль", rub(profit), f"ROI {profit / (tot['затраты'] + fixed):.1f}×" if tot["затраты"] + fixed else None)
    show = camp.copy()
    for col in ["средний_чек", "затраты", "ожидаемая_выручка", "маржинальная_прибыль"]:
        show[col] = show[col].map(rub)
    show["конверсия"] = show["конверсия"].map(pct)
    show["конверсия_безубыточности"] = show["конверсия_безубыточности"].map(pct)
    show["ROI"] = show["ROI"].map(lambda x: f"{x:.1f}×")
    st.dataframe(show.drop(columns=["повод"]), hide_index=True, width="stretch")
    st.caption("Конверсия безубыточности — какая доля адресатов должна записаться, чтобы окупить переменные затраты. "
               "Почти везде она ниже 5%: канал дешёвый, чек высокий.")

    st.divider()
    st.subheader("Пилот: «Один визит» × профгигиена (предложение аналитиков)")
    pilot = pilot_hygiene(ds)
    a, b = st.columns([2, 3])
    a.dataframe(pd.crosstab(pilot["шаблон"], pilot["волна"], margins=True, margins_name="Итого"),
                width="stretch")
    w1 = pilot[pilot["волна"].str.startswith("Волна 1")]
    check = st.select_slider("Чек повторного визита, ₽", [7535, 9000, 9500, 10443], 9000)
    budget = st.select_slider("Бюджет пилота, ₽", [0, 5000, 10000, 25000, 50000], 10000)
    need = E.breakeven_patients(budget, check, prm["margin"]) if budget else 1
    b.markdown(f"""
* Волна 1: **{len(w1)}** пациентов (пауза ≥ 180 дн.), всего с волной 2 — **{len(pilot)}**.
* Один возвращённый пациент приносит **{rub(check * prm['margin'])}** маржинальной прибыли.
* Чтобы окупить **{rub(budget)}**, нужно вернуть **{need}** доп. пациентов — это **+{pct(need / len(w1))}** к конверсии волны 1.
* Исторически после первой гигиены за 180 дн. возвращаются ~55% — значит, **45% уходят без напоминания**.
* Размер выборки: чтобы статистически увидеть прирост возврата 45% → 60%, нужно **{E.ab_sample_size(.45, .15)}**
  пациентов в каждой группе. 78 человек хватит для проверки процесса, а для вывода об эффекте —
  объединяем поводы гигиены по всей базе (сейчас к отправке **{offers['повод'].isin(['hygiene_recall', 'hygiene_caries', 'implant_care']).sum()}** пациентов).
""")
    seed = st.number_input("Seed случайного разбиения", 0, 9999, 42)
    rng = np.random.default_rng(int(seed))
    split = pilot.assign(группа=np.where(rng.random(len(pilot)) < 0.75, "Тест (сообщение)", "Контроль (без контакта)"))
    st.download_button("⬇️ Список пилота с A/B-разметкой (CSV)",
                       to_csv(split[["id_пациента", "фамилия", "имя", "пауза_дней", "волна", "шаблон", "группа",
                                     "услуги_гигиены"]]), "ilfa_pilot_ab.csv")

# ------------------------------------------------------------------ качество
with tabs[5]:
    st.subheader("Сверка и качество данных")
    v = ds.visits
    checks = pd.DataFrame([
        ("Файлов прочитано / карточек", f"{len(v)}"),
        ("Уникальных номеров визита", f"{v['id_визита'].nunique()}"),
        ("Уникальных пациентов (по ФИО)", f"{v['id_пациента'].nunique()}"),
        ("Позиций всего", f"{len(ds.items)}"),
        ("Карточек без позиций", f"{(v['число_позиций'] == 0).sum()}"),
        ("Позиций, не найденных в справочнике услуг", f"{ds.items['вид_позиции'].eq('требует классификации').sum()}"),
        ("Карточек без пола", f"{(v['пол'] == '').sum()}"),
        ("Телефон заполнен", f"{(v['телефон'] != '').sum()} — в обезличенной выгрузке телефонов нет"),
        ("Сумма услуг", rub(ds.services["сумма"].sum())),
        ("Сумма всех позиций (с товарами и оплатами)", rub(ds.items["сумма"].sum())),
    ], columns=["Проверка", "Результат"])
    st.dataframe(checks, hide_index=True, width="stretch")
    st.markdown("**Журнал замечаний парсера**")
    st.dataframe(ds.issues, hide_index=True, width="stretch")
    st.markdown("**Распределение позиций по виду и категории**")
    st.dataframe(ds.items.groupby(["вид_позиции", "категория"]).agg(позиций=("сумма", "size"), сумма=("сумма", "sum"))
                 .reset_index(), hide_index=True, width="stretch")
