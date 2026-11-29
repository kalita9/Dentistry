"""Анализ выгрузки Ильфа. Python 3.10+, pandas, openpyxl, matplotlib.
Положите ilfa_visits.xlsx рядом со скриптом и запустите Run в PyCharm.
Или: python analysis.py --input ilfa_visits.xlsx --out analytics
"""
import argparse
from decimal import Decimal
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FuncFormatter
import numpy as np
import pandas as pd

PID, VID, DAY, NAME = "id_пациента", "id_визита", "дата_визита", "наименование"
WINDOW, MIN_N = 90, 50
BLUE, TEAL, GRAY = "#27578A", "#087C72", "#435662"
MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def kopeck(value):
    money = Decimal(str(value)) * 100
    if not money.is_finite() or money != money.to_integral_value():
        raise ValueError(f"Сумма с неизвестной точностью: {value}")
    return int(money)


def fmt(x, digits=0):
    return f"{x:,.{digits}f}".replace(",", " ").replace(".", ",")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    sheets = pd.read_excel(path, sheet_name=None, header=4, dtype={PID: str, VID: str})
    p, v, s = [sheets[name].copy() for name in ["Пациенты", "Визиты", "Услуги"]]
    dates = pd.to_datetime(p.дата_среза).drop_duplicates()
    require(len(dates) == 1 and dates.notna().all(), "Требуется одна дата среза")
    cutoff = dates.iloc[0]
    v[DAY] = pd.to_datetime(v[DAY])
    require(v[DAY].notna().all() and v[DAY].max() <= cutoff, "Некорректная дата визита")
    for df, key in [(p, PID), (v, VID)]:
        require(df[key].notna().all() and df[key].is_unique, f"Нарушена уникальность {key}")
    require(set(p[PID]) == set(v[PID]), "Нарушена связь визитов с пациентами")
    require(not s.duplicated([VID, "номер_позиции"]).any(), "Дубли номеров позиций")
    linked = s.merge(v[[VID, PID, DAY]], on=VID, how="left", validate="m:1", suffixes=("", "_визит"))
    require(linked[PID].eq(linked[PID+"_визит"]).all() and
            pd.to_datetime(linked[DAY]).eq(linked[DAY+"_визит"]).all(), "Позиция с неверной привязкой")
    items = s.loc[s.вид_позиции.eq("услуга")].copy()
    items["коп"] = items.сумма.map(kopeck)
    v["коп"] = v.сумма_услуг.map(kopeck)
    p["коп"] = p.сумма_услуг.map(kopeck)
    require(items[NAME].notna().all(), "У услуги отсутствует название")
    vcheck = v.set_index(VID)
    pcheck = p.set_index(PID)
    for observed, expected in [
        (s.groupby(VID).size(), vcheck.число_позиций),
        (items.groupby(VID).коп.sum(), vcheck.коп),
        (v.groupby(PID).коп.sum(), pcheck.коп),
        (v.groupby(PID).size(), pcheck.число_визитов),
    ]:
        require(observed.reindex(expected.index, fill_value=0).eq(expected).all(), "Расхождение с исходной сводкой")
    return p, v, items, cutoff


def csv(df, out, filename):
    df.to_csv(out / filename, index=False, sep=";", encoding="utf-8-sig", decimal=",",
              date_format="%Y-%m-%d", float_format="%.4f")


def return_rates(index, key, cutoff):
    # Первый наблюдаемый день получения услуги для каждого пациента; один голос на услугу.
    index = index.sort_values(DAY).drop_duplicates([PID, key])
    eligible = index[index[DAY] <= cutoff - pd.Timedelta(days=WINDOW)].copy()
    eligible["вернулся"] = eligible.интервал.between(1, WINDOW)
    eligible["срок"] = eligible.интервал.where(eligible.вернулся)
    table = eligible.groupby(key).agg(пациентов=(PID, "size"), вернулись=("вернулся", "sum"),
                                      медиана_дней_у_вернувшихся=("срок", "median"))
    table["возврат_проц"] = 100 * table.вернулись / table.пациентов
    return table.reset_index().sort_values(["возврат_проц", "пациентов", key], ascending=[False, False, True])


def economics(items, key):
    t = items.groupby(key).agg(сумма_коп=("коп", "sum"), единиц=("количество", "sum"),
                               позиций=("коп", "size"), визитов=(VID, "nunique"), пациентов=(PID, "nunique"))
    t = t.sort_values("сумма_коп", ascending=False)
    t["доля_проц"] = t.сумма_коп / items.коп.sum() * 100
    t["сумма_руб"] = t.pop("сумма_коп") / 100
    t["средняя_сумма_за_единицу"] = t.сумма_руб / t.единиц.replace(0, np.nan)
    return t.reset_index()


def chart(out, pdf, slug, title, subtitle, draw, foot, left=.12):
    fig, ax = plt.subplots(figsize=(12, 6.6))
    fig.subplots_adjust(left=left, right=.94, top=.79, bottom=.21)
    fig.text(.06, .93, title, fontsize=19, weight="bold", color="#17344A")
    fig.text(.06, .865, subtitle, fontsize=11, color=GRAY)
    fig.text(.06, .045, foot, fontsize=10, color=GRAY)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0, pad=7, labelsize=10)
    draw(ax, fig)
    pdf.savefig(fig)
    fig.savefig(out / (slug + ".png"), dpi=165)
    plt.close(fig)


def analyze(path, out):
    out.mkdir(parents=True, exist_ok=True)
    p, v, s, cutoff = load(path)
    period = f"{v[DAY].min():%d.%m.%Y} – {cutoff:%d.%m.%Y}"
    days = v[[PID, DAY]].drop_duplicates().sort_values([PID, DAY]).copy()
    days["интервал"] = (days.groupby(PID)[DAY].shift(-1) - days[DAY]).dt.days
    first = days.drop_duplicates(PID).copy()
    first["группа"] = "Первый визит в периоде"
    baseline = return_rates(first, "группа", cutoff)
    # Любая карточка другого дня, в том числе без позиций, является возвратом.
    event = s[[PID, DAY, NAME, "категория"]].merge(days, on=[PID, DAY], validate="m:1")
    rate = return_rates(event, NAME, cutoff)
    rate_cat = return_rates(event, "категория", cutoff)
    selected = rate[rate.пациентов >= MIN_N].head(5)
    count = v.groupby(PID).size()
    multi_day = days.groupby(PID).size().gt(1).sum()
    pat = p[[PID]].copy()
    pat["визиты"] = pat[PID].map(count)
    pat["дней_посещения"] = pat[PID].map(days.groupby(PID).size())
    pat["LTV_руб"] = p.коп / 100
    value = pat.LTV_руб
    pat["группа"] = pd.cut(pat.визиты, [0, 1, 3, 6, np.inf], labels=["1", "2–3", "4–6", "7+"])
    groups = pat.groupby("группа", observed=True).agg(пациентов=(PID, "size"),
                    средний_LTV=("LTV_руб", "mean"), медианный_LTV=("LTV_руб", "median"),
                    сумма_услуг=("LTV_руб","sum")).reset_index()
    v["месяц"] = v[DAY].dt.to_period("M")
    v["первый_день"] = v[PID].map(first.set_index(PID)[DAY])
    v["после_первого_дня"] = v[DAY] > v.первый_день
    month = v.groupby("месяц").agg(визитов=(VID, "size"), пациентов=(PID, "nunique"), коп=("коп", "sum"),
                                   визитов_после_первого_дня=("после_первого_дня", "sum"))
    month = month.reindex(pd.period_range(v.месяц.min(),cutoff.to_period("M"),freq="M"), fill_value=0)
    month.index.name = "месяц"
    month["сумма_услуг_руб"] = month.pop("коп")/100
    month["сумма_услуг_на_визит"] = month.сумма_услуг_руб / month.визитов.replace(0,np.nan)
    monthly = month.reset_index()
    econ, econ_cat = economics(s, NAME), economics(s, "категория")
    metrics = {
        "период": period, "пациентов": len(p), "визитов": len(v),
        "повторных_карточек_после_первой": len(v)-len(p),
        "пациентов_с_2_и_более_карточками": int((count>=2).sum()),
        "пациентов_вернувшихся_в_другой_день": int(multi_day),
        "пациентов_вернувшихся_в_другой_день_проц": 100*multi_day/len(p),
        "повторных_дней_посещения": len(days)-len(p), "карточек_сверх_одной_в_день":len(v)-len(days),
        "услуги_руб": s.коп.sum()/100, "исторический_LTV_средний": value.mean(),
        "исторический_LTV_медиана": value.median(), "пациентов_с_нулевым_LTV": int((value==0).sum()),
        "медиана_дней_от_первого_до_второго_среди_вернувшихся_за_период":first.интервал.median(),
        "медиана_между_всеми_соседними_днями_посещения": days.интервал.median(),
    }
    tables = [(baseline,"baseline_90d"), (rate,"returns_by_service"), (rate_cat,"returns_by_category"),
              (econ,"service_economics"), (econ_cat,"category_economics"), (monthly,"months"),
              (pat,"patient_ltv"), (groups,"visit_groups")]
    for t, name in tables:
        csv(t,out,name+".csv")
    csv(pd.DataFrame(metrics.items(),columns=["показатель","значение"]),out,"summary.csv")

    def ltv_plot(ax, fig):
        x = np.arange(len(groups))
        for offset, col, color, legend in [(-.19,"средний_LTV",BLUE,"Средний"),(.19,"медианный_LTV",TEAL,"Медианный")]:
            b=ax.bar(x+offset, groups[col]/1000, width=.36, color=color,label=legend)
            ax.bar_label(b, labels=[fmt(n/1000,1) for n in groups[col]],padding=4)
        ax.set_xticks(x,[f"{a} виз.\\n{fmt(n)} пациентов".replace("\\n","\n") for a,n in zip(groups.группа,groups.пациентов)])
        ax.set_ylim(0,max(groups.средний_LTV.max(),groups.медианный_LTV.max())/1000*1.25)
        ax.set_ylabel("тыс. ₽ на пациента"); ax.legend(frameon=False,loc="upper left")

    def months_plot(ax, fig):
        ax2=ax.twinx()
        positions=np.arange(len(monthly))
        bars=ax.bar(positions,monthly.сумма_услуг_руб/1e6,color="#96CBC5",label="Сумма услуг")
        line,=ax2.plot(positions,monthly.визитов,marker="o",color=BLUE,label="Карточки визитов")
        ax.set_ylabel("млн ₽"); ax2.set_ylabel("визиты",color=BLUE); ax2.set_ylim(0,monthly.визитов.max()*1.22)
        ax.set_xticks(positions,[f"{MONTHS[m.month-1]}\n{m.year}" for m in monthly.месяц])
        ax2.spines[["top","left"]].set_visible(False)
        ax.legend([bars,line],["Сумма услуг","Карточки визитов"],frameon=False,loc="upper left",ncol=2)

    def category_plot(ax, fig):
        top=econ_cat.head(7).iloc[::-1]
        bars=ax.barh(top.категория,top.сумма_руб/1e6,color=TEAL)
        ax.bar_label(bars,labels=[fmt(v/1e6,1) for v in top.сумма_руб],padding=5)
        ax.set_xlim(0,top.сумма_руб.max()/1e6*1.18); ax.set_xlabel("Начислено за услуги, млн ₽")

    def return_plot(ax, fig):
        top=selected.iloc[::-1]
        require(len(top)>0, "Нет услуг с достаточным числом наблюдений для графика")
        y=np.arange(len(top))
        bars=ax.barh(y,top.возврат_проц,color=BLUE,height=.57)
        ax.set_yticks(y,[textwrap.fill(n,46) for n in top[NAME]],fontsize=9)
        ax.bar_label(bars,labels=[f"{fmt(a,1)}%   ·   {fmt(b)} из {fmt(n)}   ·   {fmt(t,1)} дн."
                      for a,b,n,t in zip(top.возврат_проц,top.вернулись,top.пациентов,top.медиана_дней_у_вернувшихся)],padding=5,fontsize=9)
        ax.set_xlim(0,145);ax.set_xticks([0,25,50,75,100]); ax.set_xlabel("Пациенты с повторным посещением, %")

    with PdfPages(out/"figures.pdf") as pdf:
        chart(out,pdf,"01_ltv","Исторический LTV по числу визитов",period+"   |   Начисления за услуги на пациента за наблюдаемый период",ltv_plot,
              f"По всей базе: среднее {fmt(value.mean())} ₽, медиана {fmt(value.median())} ₽. Включены пациенты с нулевой суммой.",.13)
        chart(out,pdf,"02_months","Как менялись визиты и сумма услуг по месяцам",period+"   |   Каждый столбец — начисления за один календарный месяц",months_plot,
              "Линия показывает число карточек визитов, включая визиты без позиций. Выгрузка охватывает один год.")
        chart(out,pdf,"03_economics","Какие направления дали наибольшую сумму услуг",period+"   |   Семь крупнейших категорий по начислениям",category_plot,
              "В расчёт входят позиции с видом «услуга». Себестоимость в выгрузке отсутствует.",.30)
        chart(out,pdf,"04_returns","После каких услуг пациенты чаще возвращались",f"Пять услуг по доле возвратов за {WINDOW} дней   |   Минимум {MIN_N} пациентов с полным окном наблюдения",return_plot,
              "Подписи: доля, число вернувшихся из числа наблюдаемых, медиана дней среди вернувшихся.\nПациент учитывается один раз для каждой услуги. Услуги одного визита могут встречаться вместе.",.34)
    print(pd.Series(metrics).to_string())
    print("\nВозврат после первого визита:\n",baseline.to_string(index=False))
    print("\nВозвраты после услуг:\n",selected.to_string(index=False))
    print("\nДинамика:\n",monthly.to_string(index=False))
    print("\nКатегории:\n",econ_cat.head(4).to_string(index=False))
    print("\nУслуги:\n",econ.head(4).to_string(index=False))
    print("\nФайлы:",out.resolve())


if __name__=="__main__":
    folder=Path(__file__).resolve().parent
    parser=argparse.ArgumentParser(description="Исторический LTV, повторные визиты и экономика услуг")
    parser.add_argument("--input",type=Path,default=folder/"ilfa_visits.xlsx")
    parser.add_argument("--out",type=Path,default=folder/"analytics")
    args=parser.parse_args()
    analyze(args.input,args.out)

