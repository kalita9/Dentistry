import sys,json; sys.path.insert(0,"/home/mollis/Projects/Dentistry")
import pandas as pd
from ilfa import load_dataset
from ilfa import analytics as A, economics as E
from ilfa.offers import build_offers, detect, TRIGGERS
ds=load_dataset(); t=detect(ds); o=build_offers(ds,t)
out={}
m=A.monthly(ds); out["monthly"]=[[f"{x:%m.%y}",round(r/1e6,2),int(v),int(n)] for x,r,v,n in zip(m.месяц,m.выручка,m.визитов,m.новых_пациентов)]
c=A.by_category(ds); out["cat"]=[[a,round(b/1e6,1),round(d*100,1)] for a,b,d in zip(c.категория,c.выручка,c.доля)]
l=E.ltv_by_visits(ds); out["ltv"]=l.round(0).values.tolist()
r=E.revenue_at_risk(ds); out["risk"]=r.round(0).values.tolist()
out["ret90"]=A.return_rate(ds,90); out["ret180"]=A.return_rate(ds,180)
out["status"]=ds.patients.статус.value_counts().to_dict()
camp=E.campaign(o,ds); out["camp_base"]=camp[["повод_название","канал","пациентов","средний_чек","затраты","ожидаемая_выручка","маржинальная_прибыль","конверсия_безубыточности"]].round(3).values.tolist()
cons=E.campaign(o,ds,{"conv_message":.04,"conv_call":.08})
for name,cc in [("base",camp),("cons",cons)]:
    out["tot_"+name]=cc[["пациентов","затраты","ожидаемая_выручка","ожидаемых_записей","маржинальная_прибыль"]].sum().round(0).to_dict()
# monthly flow of new triggers (planned) next 6 months
pl=t[t.статус=="Запланировано"]; out["flow"]=pl.срок.dt.to_period("M").astype(str).value_counts().sort_index().to_dict()
out["tones"]=o.тон_название.value_counts().to_dict()
out["due_by"]=o[o.статус=="К отправке"].повод_название.value_counts().to_dict()
out["top_services"]=A.top_services(ds,5)[["наименование","выручка"]].values.tolist()
out["weekday"]=A.weekday_load(ds).values.tolist()
out["empty_cards"]=int((ds.visits.число_позиций==0).sum())
print(json.dumps(out,ensure_ascii=False,default=str,indent=0))
