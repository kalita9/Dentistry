"""Вымышленные визиты для публичного показа."""
import pandas as pd


def demo_tables():
    hygiene = "Профессиональная гигиена полости рта и зубов 1-я категория сложности (полный комплекс, включая Optragate)"
    care = "Лечение кариеса средней степени сложности"
    ortho = "Ортодонтическая коррекция (плановое посещение)"
    temporary = "Временная пломба // Терапия"
    plans = [
        [(0, hygiene, 8500)],
        [(141, hygiene, 8000)],
        [(48, care, 12500), (160, temporary, 2500)],
        [(22, ortho, 9000), (111, ortho, 9000), (252, ortho, 10000)],
        [(33, care, 15000), (196, hygiene, 8500), (300, care, 15000)],
        [(74, care, 12000)],
        [(273, hygiene, 8500)],
    ]
    visits, items = [], []
    for patient, plan in enumerate(plans, start=1):
        for day, service, price in plan:
            visit = str(len(visits) + 1)
            visits.append(dict(id_визита=visit, id_пациента=f"demo-{patient}",
                               дата_визита=pd.Timestamp("2025-01-08") + pd.Timedelta(days=day),
                               фамилия="Демопациент", имя=f"№ {patient}", отчество="", пол="",
                               телефон="", комментарий="", число_позиций=1))
            items.append(dict(id_визита=visit, номер_позиции=1, наименование=service,
                              врач="Демоврач", количество=1, цена=price, сумма=price))
    return pd.DataFrame(visits), pd.DataFrame(items), pd.DataFrame(columns=["событие"])
