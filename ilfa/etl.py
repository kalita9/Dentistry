"""Загрузка архива карточек визитов (.xls) в две нормализованные таблицы.

Каждый файл «Визит № N.xls» — одна карточка: сверху пары «поле: значение»,
ниже блок «Товары и услуги» с колонками Наименование / Врач / Количество / Цена / Сумма.

Результат:
    visits — одна строка на карточку визита;
    items  — одна строка на позицию (услугу, товар, оплату) внутри визита.
"""
from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
import xlrd

HEADER_FIELDS = {
    "№": "id_визита",
    "Дата визита": "дата_визита",
    "Склад": "склад",
    "Фамилия": "фамилия",
    "Имя": "имя",
    "Отчество": "отчество",
    "Пол": "пол",
    "Телефон": "телефон",
    "Контрагент": "контрагент",
    "Автор": "автор",
    "Комментарий": "комментарий",
}
ITEM_COLUMNS = ["наименование", "врач", "количество", "цена", "сумма"]
SEX = {"жен": "Ж", "ж": "Ж", "женский": "Ж", "муж": "М", "м": "М", "мужской": "М"}
FILE_RE = re.compile(r"Визит № (\d+)\.xls$")


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"\s+", " ", str(value)).strip()


def _date(value, datemode: int):
    if isinstance(value, float):
        return datetime(*xlrd.xldate_as_tuple(value, datemode)[:3])
    text = _text(value)
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%Y %H:%M:%S", "%d.%m.%y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    raise ValueError(f"Не удалось разобрать дату: {value!r}")


def _number(value) -> float:
    if value in ("", None):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    return float(str(value).replace("\xa0", "").replace(" ", "").replace(",", "."))


def patient_key(surname: str, name: str, patronymic: str) -> str:
    """Стабильный обезличенный id пациента: ФИО уникально определяет пациента (условие кейса)."""
    fio = "|".join(part.strip().lower().replace("ё", "е") for part in (surname, name, patronymic))
    return hashlib.sha256(fio.encode("utf-8")).hexdigest()[:16]


def parse_card(path: str | Path) -> tuple[dict, list[dict], list[dict]]:
    """Разбирает одну карточку. Возвращает (визит, позиции, замечания)."""
    path = Path(path)
    book = xlrd.open_workbook(str(path), logfile=open(os.devnull, "w"))
    sheet = book.sheet_by_index(0)
    visit: dict = {"исходный_файл": path.name}
    issues: list[dict] = []
    row = 0
    while row < sheet.nrows:
        key = _text(sheet.cell_value(row, 0))
        if key == "Товары и услуги":
            break
        if key in HEADER_FIELDS:
            raw = sheet.cell_value(row, 1) if sheet.ncols > 1 else ""
            field = HEADER_FIELDS[key]
            visit[field] = _date(raw, book.datemode) if field == "дата_визита" else _text(raw)
        row += 1
    else:
        issues.append({"исходный_файл": path.name, "строка_excel": None, "событие": "нет блока «Товары и услуги»"})

    for field in HEADER_FIELDS.values():
        visit.setdefault(field, "")
    visit["пол"] = SEX.get(visit["пол"].lower(), visit["пол"])
    m = FILE_RE.search(path.name)
    if m and visit["id_визита"] != m.group(1):
        issues.append({"исходный_файл": path.name, "строка_excel": 1,
                       "событие": f"номер в файле {visit['id_визита']} ≠ номеру в имени"})
    visit["id_пациента"] = patient_key(visit["фамилия"], visit["имя"], visit["отчество"])

    items: list[dict] = []
    row += 2  # пропускаем строку «Товары и услуги» и заголовок таблицы
    for r in range(row, sheet.nrows):
        values = [sheet.cell_value(r, c) if c < sheet.ncols else "" for c in range(5)]
        if all(_text(v) == "" for v in values):
            continue
        item = dict(zip(ITEM_COLUMNS, values))
        item["наименование"] = _text(item["наименование"])
        item["врач"] = _text(item["врач"])
        if item["врач"].isupper():  # «ОСМАНОВ ИЛЬЯС …» → «Османов Ильяс …»
            item["врач"] = item["врач"].title()
        for col in ("количество", "цена", "сумма"):
            item[col] = _number(item[col])
        if not item["наименование"]:
            issues.append({"исходный_файл": path.name, "строка_excel": r + 1, "событие": "пустое наименование позиции"})
        items.append({"id_визита": visit["id_визита"], "номер_позиции": len(items) + 1,
                      **item, "строка_excel": r + 1})
    visit["число_позиций"] = len(items)
    return visit, items, issues


def _safe_parse(path):
    try:
        return parse_card(path)
    except Exception as exc:  # битый файл не должен ронять всю загрузку
        return None, [], [{"исходный_файл": Path(path).name, "строка_excel": None, "событие": f"ошибка чтения: {exc}"}]


def load_folder(folder: str | Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Читает все «Визит № *.xls» из папки (8 652 файла ≈ 3–4 с). Возвращает (visits, items, issues)."""
    files = sorted(Path(folder).glob("*.xls"))
    if not files:
        raise FileNotFoundError(f"В папке {folder} нет .xls-файлов")
    visits, items, issues = [], [], []
    for path in files:
        visit, rows, problems = _safe_parse(path)
        if visit is not None:
            visits.append(visit)
        items.extend(rows)
        issues.extend(problems)
    v = pd.DataFrame(visits)
    v["дата_визита"] = pd.to_datetime(v["дата_визита"])
    dup = v["id_визита"].duplicated(keep=False)
    for name in v.loc[dup, "исходный_файл"]:
        issues.append({"исходный_файл": name, "строка_excel": None, "событие": "повтор номера визита"})
    i = pd.DataFrame(items, columns=["id_визита", "номер_позиции", *ITEM_COLUMNS, "строка_excel"])
    q = pd.DataFrame(issues, columns=["исходный_файл", "строка_excel", "событие"])
    return v, i, q
