"""Search only the caller's authorized snapshot. Local mode quotes the source."""
import os
import re
from functools import lru_cache
from threading import Lock
import numpy as np
from ai_search import search
from answer import answer
from followups import is_followup, list_followups
from filing import suggest
from archive import authorized
import cavt_store as store

ID = re.compile(r"\b(?:LAB-\d{3}-\d{3}(?:-(?:IN|MIN|COST))?|D\d{3}|SCAN-\d{3}|[\da-f]{32}|(?:payroll|procurement|finance)-v\d+)\b",re.I)
COST = re.compile(r"cost|estimate|تكلف|كلف|تقدير",re.I)
SALARY = re.compile(r"salary|salaries|payroll|راتب|رواتب",re.I)
STOP = set("where which what how why the with from have this latest current approved procedure procedures for are was does who and when that tell about many please document show في ما من هو كم هي على عن الى ما هي هل هذا".split())
GROUPS = [("buy buying purchase purchasing شراء لشراء عروض عرض سعر السعر اسعار price offers","purchase"),
          ("equipment معدات المعدات جهاز أجهزة","equipment"),("training تدريب التدريب","training"),("welding لحام اللحام","welding"),
          ("student students طالب طلاب الطلاب","students"),("reply response deadline due للرد الرد موعد","deadline"),
          ("salary salaries راتب رواتب راتبا الرواتب راتب المدرب مدرب","salary"),
          ("places seats المقاعد مقاعد مقعدا","places"),("cost estimate تكلفة التكلفة التقديرية","cost")]
ALIASES = {word:key for words,key in GROUPS for word in words.split()}


@lru_cache(maxsize=512)
def tokens(text):
    text=re.sub(r"[\u064b-\u065f]","",text)
    words = re.findall(r"\w+",text.lower().translate(str.maketrans("أإآ","ااا")))
    return {ALIASES.get(w,w) for w in words if len(w)>1 and w not in STOP}


def cloud():
    return os.getenv("CAVT_CLOUD") == "1"


@lru_cache(maxsize=1)
def client():
    from openai import OpenAI
    return OpenAI(timeout=40,max_retries=0)


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(os.environ["CAVT_EMBEDDINGS"])


@lru_cache(maxsize=640)
def vector(text):
    return encoder().encode(text,normalize_embeddings=True)


model_lock=Lock()


def rank(question,pieces):
    match=ID.search(question)
    if match:
        key=match.group().lower()
        pieces=[p for p in pieces if key in (p["card"]["id"].lower(),p["card"]["case_id"].lower())]
    if (COST.search(question) or (match and match.group().upper().endswith("-COST"))) and match and match.group().upper().startswith("LAB"):
        pieces=[p for p in pieces if p["card"]["type"]=="estimate"]
    if SALARY.search(question):
        pieces=[p for p in pieces if SALARY.search(p["card"]["title"])]
    if not pieces:
        return []
    if match and match.group().upper().startswith("LAB") and not match.group().upper().endswith(("-IN","-MIN","-COST")):
        if re.search(r"selected|decision|committee|قرار",question,re.I):
            pieces=[p for p in pieces if p["card"]["type"]=="minutes"]
        elif tokens(question) & {"places","deadline"}:
            pieces=[p for p in pieces if p["card"]["type"]=="letter"]
        elif not COST.search(question):
            # A case overview needs both the decision and the original letter.
            return sorted(pieces,key=lambda p:p["card"]["type"]!="minutes")[:4]
    if not pieces:
        return []
    if os.getenv("CAVT_EMBEDDINGS"):
        with model_lock:
            vectors=np.stack([vector(p["card"]["title"]+"\n"+p["text"][:5000]) for p in pieces])
            return search(question,"authorized",pieces,vectors,encoder(),top=4)
    terms=tokens(ID.sub("",question))
    scored=[]
    for p in pieces:
        title=tokens(p["card"]["title"])
        body=tokens(p["text"])
        score=len(terms & body)+2*len(terms & title)
        if "partner x" in question.lower() and "partner x" in p["text"].lower():
            score+=5
        if re.search(r"\bfiled?\b|filing|حفظ|أرشفة",question,re.I) and p["card"]["type"]=="procedure" and "filing" in title:
            score+=10
        if match and p["card"]["type"]=="letter" and terms & {"deadline","places"}:
            score+=6
        if match or (score and len(terms & (title|body)) >= min(2,len(terms))) or score>=5:
            scored.append((score,p))
    scored.sort(key=lambda x:-x[0])
    return [p for score,p in scored[:4] if score>=scored[0][0]*0.65]


def excerpt(question,p):
    text=p["text"]
    pages=re.split(r"(?m)(?=^\[p\.\d+\]$)",text)
    if len(pages)>1:
        group=re.search(r"\bG\d+\b",question,re.I)
        if group:
            for page in pages[1:]:
                if re.search(r"(?im)^"+group.group()+r"[ \t]+",page):
                    return page.strip()[:850]
        if "places" in tokens(question) and len(pages)>2:
            return pages[2].strip()[:850]
        if "deadline" in tokens(question):
            return pages[1].strip()[:850]
    if len(text)<650:
        return text
    terms=tokens(ID.sub("",question))
    chunks=[text[i:i+600] for i in range(0,len(text),540)]
    return max(chunks,key=lambda c:len(terms & tokens(c)))


# Rephrasing is about the prior evidence. A fresh archive search for words
# such as "in" and "Arabic" can select completely unrelated documents.
RESTATEMENT = re.compile(
    r"^(?:(?:please|can you|could you|would you|please can you)\s+)*"
    r"(?:(?:explain|translate|summari[sz]e|rephrase|repeat|simplify|rewrite|say|give me)"
    r"\s+(?:it|this|that|them|those|these|the (?:previous |last )?(?:answer|response))\b"
    r"|(?:explain|translate|summari[sz]e|repeat|say)?\s*(?:in|into|to) (?:arabic|english)\b"
    r"|(?:اشرح|وضح|ترجم|لخص|بسّط)(?:ه|ها|هم|لي|ليها| لي)?\s*(?:لي |هذا |ذلك |الجواب |الإجابة )?"
    r"(?:بالعربي(?:ة)?|بالإنجليزي(?:ة)?|بالانجليزي(?:ة)?|ببساطة|[؟?.!]*$)"
    r"|(?:بالعربي(?:ة)?|بالإنجليزي(?:ة)?|بالانجليزي(?:ة)?)\s*[؟?.!]*$)", re.I
)


CONTEXTUAL = re.compile(
    r"^(?:and |what if |what about |how about |why\b|when is it|its |وماذا|وما |ومتى|ماذا لو|طيب |هل هذا)"
    r"|\b(?:it|this|that|these|those|they|its|earlier|previous|above|same|exactly|first answer)\b"
    r"|(?:السابق|المذكور|الأول|بالضبط|نفسه|قارن بين)", re.I)
VERSIONS = re.compile(r"\b(?:versions?|revisions?|v\d+)\b|إصدار|نسخة|النسخ",re.I)


def version_context(db,uid,key,q,ar):
    """Only compare approved versions the caller can still read."""
    rows=[v for v in store.document_versions(db,uid,key) if v["status"]=="approved"]
    if not rows:
        return []
    requested=re.findall(r"(?:\b(?:version|revision|v)|الإصدار|إصدار)\s*(\d+)",q,re.I)
    if requested:
        labels={f"v{n}" for n in requested}
        if not labels.issubset({v["version"].lower() for v in rows}):
            return []
        chosen=[v for v in reversed(rows) if v["version"].lower() in labels]
    else:
        chosen=rows[-2:][::-1] if len(rows)>1 else []
    pieces=[]
    for row in chosen[:4]:
        v=store.document_version(db,uid,key,row["id"])
        if not v:
            return []
        status="approved" if v["id"]==rows[-1]["id"] else "superseded"
        card=dict(id=key,version=v["version"],status=status,title=v["title"],date="",type="document")
        pieces.append(dict(card=card,location=v["version"],text=v["content"]))
    return pieces


SHORT_LAB = re.compile(
    r"\b(?:lab|المختبر|مختبر|المعمل|معمل)\s*(?:رقم\s*|no\.?\s*|[-#]\s*)?(\d{1,3})(?![\w-])",
    re.I)
CASE = re.compile(r"LAB-\d{3}-\d{3}")


def lab_options(pieces,number):
    # Group the permitted letters and minutes by case, never by a number in the body.
    cases={}
    for piece in pieces:
        card=piece["card"]
        key=card.get("case_id","")
        if not CASE.fullmatch(key) or int(key[-3:])!=number or card["type"] not in {"letter","minutes"}:
            continue
        if key not in cases or card["type"]=="minutes":
            title=re.split(r"\s+(?:letter|minutes)\s*/",card["title"],flags=re.I)[0]
            cases[key]=dict(id=card["id"],source=key,version=card["version"],
                            preview=title,status=card["status"])
    return [cases[key] for key in sorted(cases)]


# A subject identifies the workshop. A task word like "wiring" alone
# is weaker evidence than the subject in "solar wiring".
LAB_SUBJECTS = {
    "solar": r"\b(?:solar|photovoltaics?|pv)\b|شمسي",
    "industrial": r"\bindustrial\b|صناعي",
    "network": r"\bnetworks?\b|شبك(?:ة|ات)",
    "electric vehicles": r"\b(?:electric vehicles?|evs?)\b|(?:سيارات|مركبات) كهربائي",
    "refrigeration": r"\brefrigeration\b|تبريد",
    "digital": r"\bdigital\b|رقمي",
}


def lab_subjects(text):
    return {name for name,pattern in LAB_SUBJECTS.items() if re.search(pattern,text,re.I)}


def lab_choice(q,options):
    value=q.strip(" .!?؟").casefold()
    if value in {"1","١","first","the first","first one","the first one","الأول","الاول","الأولى"}:
        return options[0] if options else None
    if value in {"2","٢","second","the second","second one","the second one","الثاني","الثانية"}:
        return options[1] if len(options)>1 else None
    subjects=lab_subjects(value)
    if subjects:
        matches=[o for o in options if subjects & lab_subjects(o["preview"])]
        return matches[0] if len(matches)==1 and len(subjects)==1 else None
    matches=[o for o in options if o["preview"] and o["preview"].casefold() in value]
    return matches[0] if len(matches)==1 else None


def lab_overview(found,ar):
    # Only summarize the structured planning minutes when all fields are present.
    minutes=next((p for p in found if p["card"]["type"]=="minutes"),None)
    if not minutes:
        return
    text=minutes["text"]
    topic=re.search(r"committee selected (.+?) for the next practical assessment",text,re.I)
    deadline=re.search(r"confirm the schedule by (\d{4}-\d\d-\d\d)",text)
    groups=re.findall(r"^G\d+\s*\|\s*(\d+)\s*\|\s*(\d{4}-\d\d-\d\d)",text,re.M)
    if not (topic and deadline and groups):
        return
    dates=sorted(day for _,day in groups)
    places=sum(int(count) for count,_ in groups)
    name=minutes["card"]["title"].split(" minutes /")[0]
    head=f'{name} [{minutes["card"]["id"]}]'
    if ar:
        return (f"{head}\nموضوع التقييم العملي · {topic[1]}\nآخر موعد لتأكيد الجدول · {deadline[1]}"
                f"\nعدد المجموعات · {len(groups)}، مجموع المقاعد · {places}\nالجلسات من {dates[0]} إلى {dates[-1]}")
    return (f"{head}\nPractical assessment · {topic[1]}\nConfirm the schedule by {deadline[1]}."
            f"\n{len(groups)} groups · {places} places · {dates[0]} to {dates[-1]}")


def respond(db,uid,q,previous=None,prior_sources=None,*,memory=None,prior_turns=None):
    ar=bool(re.search(r"[\u0600-\u06ff]",q) or re.search(r"\barabic\b",q,re.I))
    last=prior_turns[-1] if prior_turns else None
    if last and last["mode"]=="clarify" and not ID.search(q) and not SHORT_LAB.search(q):
        chosen=lab_choice(q,last["sources"])
        if chosen:
            q=SHORT_LAB.sub(chosen["source"],last["question"],count=1)
            ar=bool(re.search(r"[؀-ۿ]",q) or re.search(r"\barabic\b",q,re.I))
    short=SHORT_LAB.search(q)
    if short and not ID.search(q):
        candidates=lab_options(authorized(db,uid),int(short[1]))
        if not candidates:
            text="لم أجد مختبراً بهذا الرقم في المستندات المتاحة." if ar else "No accessible lab case matches that number."
            return dict(answer=text,sources=[],mode="local")
        chosen=lab_choice(q,candidates)
        if not chosen and (len(candidates)>1 or lab_subjects(q)):
            text="أي مختبر تقصد؟" if ar else f"Which Lab {int(short[1])} do you mean?"
            text+="\n"+"\n".join(f'{n}. {c["preview"]} · {c["source"]}' for n,c in enumerate(candidates,1))
            return dict(answer=text,sources=candidates,mode="clarify")
        q=SHORT_LAB.sub((chosen or candidates[0])["source"],q,count=1)
    direct=ID.search(q)
    if direct and direct.group().upper().startswith("LAB-"):
        # Preserve context within this case, without carrying the previous
        # case's claims or the list of alternatives into the generation prompt.
        key=direct.group().upper()[:11]
        same_topic=prior_turns and prior_turns[-1]["mode"]!="clarify" and all(
            src["id"][:11].upper()==key
            for turn in prior_turns for src in turn["sources"])
        if not same_topic:
            memory=None
    refs=prior_sources or ([(previous,None)] if previous else [])
    if not direct and prior_turns and re.search(r"first (?:answer|question|document)|السؤال الأول|الإجابة الأولى",q,re.I):
        refs=[(src["id"],src["version"]) for src in prior_turns[0]["sources"]]
    restate=bool(RESTATEMENT.match(q) and not direct)
    related=bool(not direct and refs and CONTEXTUAL.search(q))
    key=direct.group() if direct else refs[0][0] if refs else None
    compare=bool(key and VERSIONS.search(q) and re.search(
        r"previous|earlier|older|compare|between|changed|version\s*\d|\bv\d|السابق|قارن|الفرق|إصدار\s*\d",q,re.I))
    if compare:
        pieces=version_context(db,uid,key,q,ar)
        restate=True
    elif related and key.startswith("LAB-") and COST.search(q) and not restate:
        pieces=rank(q+" "+key[:11],authorized(db,uid,True))
        restate=True
    elif restate or (related and not is_followup(q)):
        if not refs:
            text="ما المستند أو الإجابة التي تقصدها؟" if ar else "Which answer or document do you mean?"
            return dict(answer=text,sources=[],mode="local")
        allowed=authorized(db,uid,any(key.endswith("-COST") for key,_ in refs))
        by_id={p["card"]["id"]:p for p in allowed}
        pieces=[]
        for key,version in refs:
            piece=by_id.get(key)
            if not piece or (version and piece["card"]["version"]!=version):
                text=("تغير المصدر السابق أو لم يعد متاحاً. أعد طرح السؤال الأصلي." if ar else
                      "A previous source changed or is unavailable. Please ask the original question again.")
                return dict(answer=text,sources=[],mode="local")
            pieces.append(piece)
        restate=True
    else:
        pieces=authorized(db,uid,bool(COST.search(q) or "-cost" in q.lower()))
    mode="local"
    if is_followup(q) or re.fullmatch(r"follow[ -]?ups?|متابعة",q,re.I):
        text,ids=list_followups(q,"authorized",pieces)
        found=[p for p in pieces if p["card"]["id"] in ids]
    else:
        found=pieces if restate else rank(q,pieces)
        for piece in found:
            snippet=excerpt(q,piece)
            loc=re.match(r"\[(p\.\d+|Summary|Costs)\]",snippet)
            if loc:
                piece["location"]+=" · "+loc.group(1)
                piece["text"]=snippet
        if not found:
            text="لا توجد أدلة كافية في المستندات المتاحة لك." if ar else "There is not enough evidence in your accessible documents."
        else:
            label="مقتطفات من المصادر" if ar else "Source extracts"
            text=label+"\n\n"+"\n\n".join(f'[{p["card"]["id"]} · {p["location"]}]\n{excerpt(q,p)}' for p in found[:2])
            if cloud():
                try:
                    text,_=answer(q,"authorized",found,None,None,client(),ranked=found,memory=memory)
                    if not text.strip():
                        raise ValueError("Empty model response")
                    mode="ai"
                except Exception as exc:
                    # Never log credentials, provider response bodies or document text.
                    import logging
                    logging.getLogger("uvicorn.error").warning(
                        "Answer generation failed (%s, HTTP %s). Using source extracts.",
                        type(exc).__name__,getattr(exc,"status_code",None))
                    mode="fallback"
                    text=label+"\n\n"+"\n\n".join(excerpt(q,p) for p in found[:2])
    if mode=="local" and direct and CASE.fullmatch(direct.group().upper()) and re.fullmatch(
        r"(?:please\s+)?(?:tell me about|summari[sz]e|describe|overview of|احكيلي عن|حدثني عن|اخبرني عن|أخبرني عن)?\s*",
        ID.sub("",q).strip(" .!?؟"),re.I):
        text=lab_overview(found,ar) or text
    sources=[]
    for p in found:
        c=p["card"]
        label=f'{c["id"]} · {p["location"]} · {c["title"]}'
        if c["status"]=="draft":
            label="DRAFT · "+label
            text=("مسودة غير معتمدة\n" if ar else "Unapproved draft\n")+text
        sources.append(dict(id=c["id"],source=label,version=c["version"],preview=excerpt(q,p),status=c["status"]))
    return dict(answer=text,sources=sources,mode=mode)


def filing(text,folders):
    if SALARY.search(text):
        return {"folder":"finance" if "finance" in folders else None,
                "reason":"Sensitive payroll material. Confirm restricted handling with the owner before saving."}
    if cloud():
        try:
            advice=suggest(text,client())
            folder=advice["folder"].split("/")[0]
            if folder in folders:
                return {"folder":folder,"reason":str(advice["reason"])}
        except Exception:
            pass
    for pattern,folder in [(r"training|تدريب|welding","Training"),(r"purchas|شراء|equipment","Purchasing"),
                           (r"letter|كتاب|مراسلة","DIWAN"),(r"cost|finance|تكلفة","finance")]:
        if folder in folders and re.search(pattern,text,re.I):
            return {"folder":folder,"reason":"Suggested from the document text. Confirm before saving."}
    return {"folder":None,"reason":"No matching rule. Choose a folder manually."}

