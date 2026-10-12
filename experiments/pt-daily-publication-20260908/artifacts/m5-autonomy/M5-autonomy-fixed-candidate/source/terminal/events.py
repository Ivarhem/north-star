"""Conservative extractive event notes. Shared subject/topic is not causation."""
import html
import re
from .domain import identity, instant

TOPICS = ("반도체", "공급", "생산", "인수", "실적", "수출", "금리", "배당", "소송", "투자", "계약")
VERBS = ("발표", "확대", "감소", "증가", "중단", "승인", "체결", "인수", "출시", "announced", "reported", "launched")


def extract(source):
    raw=source["raw"]
    values=[raw.get(k,"") for k in ("summary","text","title")] if isinstance(raw,dict) else [raw]
    text=" ".join(v for v in values if isinstance(v,str))
    text=html.unescape(re.sub(r"<[^>]*>"," ",text))
    text=re.sub(r"\s+"," ",text).strip()
    sentences=re.split(r"(?<=[.!?。])\s+",text)
    chosen=next((s for s in sentences if any(v in s.lower() for v in VERBS)),sentences[0] if sentences else "")
    if not chosen:return None
    # No invented event datetime: this is the source's report time only.
    actor=None
    if source.get("actor") and source["actor"] in chosen:actor=source["actor"]
    else:
        match=re.match(r"([\w가-힣·&-]{2,40})(?:은|는|이|가)\s",chosen)
        if match:actor=match[1]
    excerpt=chosen[:240]+("…" if len(chosen)>240 else "")
    topics=[topic for topic in TOPICS if topic in chosen]
    return {"text":excerpt,"actor":actor,"topics":topics,"event_at":None,"reported_at":source.get("published_at"),
            "excerpt":excerpt,"relationship":"reported_event" if any(v in chosen.lower() for v in VERBS) else "source_excerpt",
            "source_ids":[source["source_id"]],"event_key":identity({"actor":actor,"text":chosen})}


def issue_records(sources,run_id):
    notes=[]
    for source in sources:
        if source.get("kind")!="article":continue
        event=extract(source)
        if event:notes.append((source,event))
    def timestamp(pair):
        try:return instant(pair[0].get("published_at")).timestamp()
        except ValueError:return float("inf")
    notes.sort(key=timestamp)
    previous={};records=[]
    for source,event in notes:
        sid=source["source_id"];keys=[]
        if event["actor"]:keys.append(("actor",event["actor"]))
        keys.extend(("topic",topic) for topic in event["topics"])
        if source.get("market") and source.get("symbol"):keys.append(("symbol",source["market"],source["symbol"]))
        related={}
        for key in keys:
            for other,prior in previous.get(key,[]):
                if timestamp((other,prior))<timestamp((source,event)) and timestamp((source,event))!=float("inf") and prior["event_key"]!=event["event_key"]:
                    related[other["source_id"]]=(other,prior,key[0])
        linked=[sid];events=[]
        for other,prior,basis in sorted(related.values(),key=lambda p:timestamp(p[:2]))[-3:]:
            linked.append(other["source_id"])
            events.append(dict(prior,relationship="related_report",link_basis=basis,
                               relation_note="같은 주체·주제 또는 명시된 종목의 다른 보도야. 인과 연결은 확인되지 않았어."))
        events.append(event)
        limitation="제목·본문의 문장과 키워드를 규칙으로 추출했어. 사건의 실제 발생 시각·인과관계는 별도 확인이 필요해."
        records.append({"record_id":"issue-"+identity({"ref":source["source_ref"],"raw":source["raw"]}),
            "stage_execution_id":run_id+":issues","scope":"issues","title":source.get("title") or event["text"],
            "symbol":source.get("symbol"),"market":source.get("market"),"source_ids":linked,
            "facts":[{"text":"원문 발췌: "+event["excerpt"],"source_ids":[sid]}],
            "hypotheses":[],"counterevidence":[{"text":"기사의 주장만으로 실제 가격 반응이나 실적 변화를 확정할 수 없어.","source_ids":[sid]}],
            "events":events,"extraction_limitation":limitation,
            "connection_state":"related_reports" if len(events)>1 else "insufficient_relationship_evidence"})
        for key in keys:
            previous[key]=(previous.get(key,[])+[(source,event)])[-3:]
    return records
