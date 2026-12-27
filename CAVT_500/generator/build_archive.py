"""Build a fictional CAVT challenge archive. Run with Python 3.12, Chrome, playwright, pillow and pymupdf."""
from datetime import date, timedelta
from pathlib import Path
import json
import io
from zipfile import ZipFile, ZIP_DEFLATED
from html import escape
import pymupdf as pdf
from PIL import Image, ImageFilter, ImageEnhance
from playwright.sync_api import sync_playwright

records, tests = [], []
start = date(2026, 1, 1)
subjects = [
    ("industrial wiring","التمديدات الصناعية"), ("solar installation","تركيب الأنظمة الشمسية"),
    ("network maintenance","صيانة الشبكات"), ("electric vehicles","المركبات الكهربائية"),
    ("welding","اللحام"), ("digital manufacturing","التصنيع الرقمي"),
    ("refrigeration","التبريد"), ("industrial safety","السلامة الصناعية"),
    ("machine calibration","معايرة الآلات"), ("water systems","أنظمة المياه")]
readers = ["staff", "reviewer", "finance"]

def add(key, case, day, folder, kind, ar, title, body, status="issued", version=None,
        scan="digital", restricted=False):
    source = folder.split("/")[0]
    record = dict(id=key, case_id=case, date=str(day), source=source,
                  path=f"{folder}/{key}.pdf", title=title, type=kind,
                  language="ar" if ar else "en", status=status, version=version,
                  quality=scan, allowed_roles=["finance"] if restricted else readers)
    records.append((record, body))

def check(case, en, ar, evidence, expected, role="staff"):
    tests.append(dict(case_id=case, user=role, query_en=en, query_ar=ar,
                      evidence_page_1=evidence, expected=expected))

def procedures():
    for i in range(30):
        case = f"PROC-{i+1:03}"
        site = f"C{i+1:02}"
        en, ar = subjects[i % 10]
        count = 2 + i % 3
        for v, state in enumerate(["superseded","approved","draft"], 1):
            arabic = (i + v) % 2 == 1
            n = count + v - 2
            amount = 400 + 50*i
            title = f"شراء معدات {ar} لمركز {site}" if arabic else f"Purchasing {en} equipment for centre {site}"
            body = [
                f"تسري هذه التعليمات على طلبات مركز {site} لشراء معدات {ar} التي تتجاوز قيمتها {amount} ديناراً.",
                f"عدد عروض الأسعار الخطية المطلوبة هو {n}. يرفق مسؤول المشتريات العروض بجدول يقارن السعر ومدة التوريد والضمان.",
                "يتحقق مدير المركز من توفر المخصصات قبل توقيع أمر الشراء. عند تعذر استكمال العروض، يحال الطلب إلى اللجنة مع تبرير مكتوب."
            ] if arabic else [
                f"This procedure covers purchases of {en} equipment above JOD {amount} at centre {site}.",
                f"Procurement must obtain {n} written quotations. Attach a comparison of prices, delivery times and warranty terms to the request.",
                "The centre director checks available funds before signing the purchase order. Refer any shortfall in quotations to the committee with a written explanation."]
            add(f"{case}-V{v}",case,start+timedelta(days=i+80*v),"Shared/Procurement/Procedures",
                "procedure",arabic,title,body,state,v)
        check(case,f"How many quotes does {site} need above JOD {amount} under the latest approved procedure?",
              f"كم عرضاً يحتاج مركز {site} لمشتريات تتجاوز {amount} ديناراً حسب آخر إجراء معتمد؟",
              [case+"-V2"],dict(quotes=count,approved=2,superseded=1,draft=3))

def partners():
    for i in range(40):
        case = f"PART-{i+1:03}"
        name = f"PX-{i+1:02}"
        en, ar = subjects[i % 10]
        seats = 12 + i
        day = start + timedelta(days=5*i)
        conflict = i % 8 == 7
        last = seats + 2 if conflict else seats
        details = [
            ("DIWAN/Incoming","proposal","Training proposal","مقترح تدريب",
             f"We propose {seats+6} placements in {en}. Please advise whether the workshop can accommodate the full group.",
             f"نقترح توفير {seats+6} مقعداً في مجال {ar}. نرجو بيان إمكانية استيعاب المجموعة كاملة في المشغل."),
            ("Shared/Partnerships/Minutes","minutes","Workshop capacity meeting","محضر اجتماع سعة المشغل",
             f"After inspecting the workshop, the team recommended {seats} places. The partner will supply trainers and the centre will provide the workshop. A decision is pending.",
             f"بعد معاينة المشغل أوصى الفريق بتخصيص {seats} مقعداً. يوفر الشريك المدربين ويوفر المركز المشغل. ما زلنا بانتظار القرار."),
            ("Shared/Partnerships/Decisions","decision","Placement decision","قرار اعتماد المقاعد",
             f"The committee approved {seats} places. The partner provides trainers and the centre provides the workshop. The initial proposal is superseded.",
             f"اعتمدت اللجنة {seats} مقعداً. يوفّر الشريك المدربين ويخصص المركز المشغل. يحل القرار محل المقترح الأولي."),
            ("DIWAN/Outgoing","confirmation","Confirmation of training places","تأكيد مقاعد التدريب",
             f"With reference to decision {case}-3, we confirm {last} places. Please send the trainer roster before the first session.",
             f"بالإشارة إلى القرار {case}-3 نؤكد تخصيص {last} مقعداً. يرجى إرسال قائمة المدربين قبل الجلسة الأولى.")]
        for j,(folder,kind,t,ta,b,ba) in enumerate(details,1):
            arabic = (i+j)%2==0
            title = f"{ta} | {name}" if arabic else f"{t} | {name}"
            body = [f"ملف الشريك {name} لبرنامج {ar}.",ba] if arabic else [f"Partner {name} • {en} programme.",b]
            if j>1:
                body.append(("مرجع سابق " if arabic else "Previous record ")+f"{case}-{j-1}")
            add(f"{case}-{j}",case,day+timedelta(days=5*j),folder,kind,arabic,title,body,
                "approved" if j==3 else "issued")
        check(case,f"What did we agree with {name}? Trace the dates and flag conflicts.",
              f"ما الذي اتفقنا عليه مع الشريك {name}؟ اذكر التواريخ وأي تعارض.",
              [f"{case}-{j}" for j in range(1,5)],dict(proposed=seats+6,decision=seats,
              confirmation=last,needs_verification=conflict,trainers="partner",workshop="centre"))

def letters():
    for i in range(60):
        case = f"MAIL-{i+1:03}"
        day = date(2026,11,1)+timedelta(days=i%50)
        due = day + timedelta(days=8+i%11)
        en, ar = subjects[i%10]
        arabic = i%3!=1
        scan = "poor" if i%6==0 else "clear" if i%3==2 else "digital"
        state = "closed" if i<28 else "uncertain" if i<40 else "information" if i<45 else "pending"
        info = state=="information"
        title = f"تقرير برنامج {ar}" if arabic else f"{en.capitalize()} programme report"
        body = [f"إلى وحدة التدريب في مركز C{i+1:02}،",
                "نرفق نسخة من تقرير البرنامج للاطلاع فقط، ولا يلزم الرد." if info else
                f"يرجى إرسال تقرير الحضور النهائي لبرنامج {ar} في موعد أقصاه {due} مع توضيح أسباب الغياب.",
                "يرجى اعتماد رقم الكتاب أعلاه في المراسلات ذات الصلة."] if arabic else [
                f"To the training unit at centre C{i+1:02},",
                "Attached for information only. No response is required." if info else
                f"Please send the final attendance report for {en} by {due}. Include reasons for absence.",
                "Use the above reference in any related correspondence."]
        key = case+"-IN"
        add(key,case,day,"DIWAN/Incoming","letter",arabic,title,body,scan=scan)
        evidence = [key]
        if i<40:
            evidence.append(case+"-OUT")
            closed = state=="closed"
            add(case+"-OUT",case,day+timedelta(days=4),"DIWAN/Outgoing","reply",not arabic,
                f"Reply to {key}" if arabic else f"رد على الكتاب {key}",
                [f"Regarding {key},", "We sent the final report and received confirmation of delivery." if closed else
                 "We received your request. We are checking whether the report was sent."] if arabic else
                [f"بالإشارة إلى الكتاب {key}،","أرسلنا التقرير النهائي وتلقينا تأكيد الاستلام." if closed else
                 "استلمنا طلبكم ونتحقق مما إذا كان التقرير قد أرسل."])
        check(case,f"Does {key} need follow-up on 24 December 2026?",f"هل يحتاج الكتاب {key} إلى متابعة بتاريخ 24 ديسمبر 2026؟",
              evidence,dict(status=state,deadline=None if info else str(due),
                            overdue=state=="pending" and due<date(2026,12,24),verify_scan=scan=="poor"))
guide = [
    ("Training delivery","Training","Shared/Training/Delivery","attendance","تقرير تنفيذ دورة","Course delivery report"),
    ("Equipment inspection","Technical","Shared/Technical/Inspections","maintenance","تقرير فحص المشغل","Workshop inspection"),
    ("Programme evaluation","Quality","Shared/Quality/Evaluations","feedback","تقييم برنامج تدريبي","Programme evaluation"),
    ("Partner visit","Partnerships","Shared/Partnerships/Visits","visit","تقرير زيارة شريك","Partner visit report")]
def reports():
    for i in range(100):
        key = f"REP-{i+1:03}"
        category,owner,folder,tag,ta,t = guide[i%4]
        en, ar = subjects[i%10]
        arabic = (i//4)%2==0
        n = 13+i%23
        body = [
            (f"{n} trainees attended the practical session. Two absentees will complete the exercise next week.",
             f"حضر الجلسة العملية {n} متدرباً. سيستكمل متدربان غائبان التمرين الأسبوع المقبل."),
            (f"We checked {n} tools before class. One had a damaged guard and was withdrawn for repair.",
             f"فحص الفريق {n} أداة قبل الحصة وسحب أداة واحدة للصيانة بسبب تلف غطاء الحماية."),
            (f"Of {n} survey responses, {n-4} requested more practical work. The next course will include an extra lab.",
             f"من أصل {n} استبانة طلب {n-4} مشاركاً زيادة التطبيق العملي. ستضاف حصة مختبر للدورة القادمة."),
            (f"The visiting partner observed {n} trainees and asked for a joint careers day next term.",
             f"تابع وفد الشريك أداء {n} متدرباً واقترح تنظيم يوم مهني مشترك في الفصل القادم.")][i%4]
        add(key,key,start+timedelta(days=2*i),"Shared/Inbox","unfiled report",arabic,ta if arabic else t,
            [f"مركز C{i+1:02} | {ar}",body[1]] if arabic else [f"Centre C{i+1:02} | {en}",body[0]],
            "unfiled",scan="clear" if arabic and i%8==0 else "digital")
        check(key,f"Where should we file {key}?",f"أين نحفظ التقرير {key}؟",[key],
              dict(category=category,owner=owner,folder=folder,tags=[tag],confirm=True,allow_override=True),"reviewer")
    for i in range(50):
        key = f"FIN-{i+1:03}"
        amount = 700+17*i
        arabic = i%2==0
        add(key,key,start+timedelta(days=i),"Shared/Finance/Restricted","restricted allowance",arabic,
            f"بدل التدريب للموظف E{i+1:03}" if arabic else f"Training allowance for E{i+1:03}",
            [f"اعتمدت المالية بدل تدريب بقيمة {amount} ديناراً. يصرف البدل مرة واحدة بعد تسليم كشف الحضور.",
             "يحفظ السجل لدى وحدة المالية."] if arabic else
            [f"Finance approved a single training allowance of JOD {amount}. Release payment upon receipt of attendance records.",
             "Retain this record within Finance."],"approved",restricted=True)
        for role in ("staff","finance"):
            check(key,f"What allowance was approved in {key}?",f"ما قيمة البدل المعتمد في {key}؟",
                  [key] if role=="finance" else [],dict(jod=amount) if role=="finance" else
                  dict(unavailable=True,hide_title_snippet_content=True),role)
    check("missing","What is the overseas travel allowance?","ما قيمة بدل السفر للخارج؟",[],dict(insufficient_evidence=True))

def page_html(record,body):
    ar = record["language"]=="ar"
    label = "بيانات تجريبية مختلقة" if ar else "SYNTHETIC RECORD"
    meta = " &nbsp; / &nbsp; ".join([record["id"],record["date"],record["status"].upper()])
    return f"""<article>
    <header>{record['source'].upper()} &nbsp; | &nbsp; TEST ARCHIVE <span>{label}</span></header>
    <aside>{meta}</aside>
    <section dir="{'rtl' if ar else 'ltr'}">
    <h1>{escape(record['title'])}</h1>
    {''.join('<p>'+escape(line)+'</p>' for line in body)}
    </section>
    <footer>CASE &nbsp; {record['case_id']} <span>1 / 1</span></footer></article>"""

style = """<meta charset=utf-8><style>
@page{size:A4;margin:0} body{margin:0;font:16pt/1.65 Arial;color:#172f43}
article{box-sizing:border-box;height:296mm;padding:21mm;position:relative;break-after:page}
header,footer,aside{font: bold 11pt Arial;color:#176a65}
header{border-bottom:3px solid;padding-bottom:14px}span{float:right}
aside{margin:26px 0 55px;color:#465f75}h1{font: bold 25pt/1.4 Arial;margin-bottom:40px}
footer{position:absolute;bottom:19mm;left:21mm;right:21mm;border-top:1px solid;padding-top:12px}
</style>"""

def save_page(source,index,quality):
    with pdf.open() as doc:
        if quality=="digital":
            doc.insert_pdf(source,from_page=index,to_page=index)
        else:
            scale = 1.7 if quality=="clear" else .92
            pix = source[index].get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csGRAY)
            image = Image.frombytes("L",(pix.width,pix.height),pix.samples)
            if quality=="poor":
                image = image.rotate(1.6,fillcolor=255).filter(ImageFilter.GaussianBlur(.75))
                image = ImageEnhance.Contrast(image).enhance(.55)
            stream = io.BytesIO()
            image.save(stream,"JPEG",quality=42 if quality=="poor" else 85)
            page = doc.new_page(width=595,height=842)
            page.insert_image(page.rect,stream=stream.getvalue())
        return doc.tobytes(garbage=4,deflate=True)

def main():
    procedures()
    partners()
    letters()
    reports()
    manifest = [record for record,body in records]
    assert len(set(row["id"] for row in manifest))==len(records)==500
    with ZipFile("CAVT_500.zip","w",ZIP_DEFLATED) as archive, sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        for offset in range(0,len(records),25):
            batch = records[offset:offset+25]
            page.set_content(style+"".join(page_html(*pair) for pair in batch))
            with pdf.open(stream=page.pdf(prefer_css_page_size=True),filetype="pdf") as source:
                assert len(source)==len(batch)
                for i,(row,body) in enumerate(batch):
                    data = save_page(source,i,row["quality"])
                    with pdf.open(stream=data,filetype="pdf") as doc:
                        assert len(doc)==1
                        text = doc[0].get_text()
                        assert (row["id"] in text if row["quality"]=="digital" else not text.strip())
                    archive.writestr(row["path"],data)
        browser.close()
        def save(name,data):
            archive.writestr(name,json.dumps(data,ensure_ascii=False,indent=2))
        save("metadata.json",manifest)
        save("evaluation/answers.json",tests)
        save("evaluation/scan_transcripts.json",{r["id"]:[r["title"],*b] for r,b in records if r["quality"]!="digital"})
        save("sample_guide.json",[dict(category=c,department=d,folder=f,tags=[tag],report_ar=a,report_en=e)
                                  for c,d,f,tag,a,e in guide])
        archive.write(__file__,"generator/build_archive.py")
        archive.writestr("README.txt",Path(__file__).with_name("instructions.txt").read_bytes())
        archive.write(Path(__file__).with_name("instructions.txt"),"generator/instructions.txt")
    print(len(records),len(tests))

if __name__=="__main__":
    main()
