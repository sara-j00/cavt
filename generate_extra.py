"""Generate additional fictional DIWAN and Shared records. Run with --help for options."""
import argparse
import json
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf
import xlsxwriter
from docx import Document
from docx.shared import Inches
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

PROGRAMS = [
    ("Solar installation", "تركيب الأنظمة الشمسية", "roof mounting"),
    ("Industrial wiring", "التمديدات الصناعية", "panel assembly"),
    ("Network maintenance", "صيانة الشبكات", "cable testing"),
    ("Refrigeration", "التبريد", "temperature control"),
    ("Digital manufacturing", "التصنيع الرقمي", "machine setup"),
    ("Electric vehicles", "المركبات الكهربائية", "battery diagnostics"),
]
ROLES = ["staff", "reviewer", "finance"]


def make_minutes(case, programme, topic, meeting, deadline, groups):
    document = Document()
    section = document.sections[0]
    section.left_margin = section.right_margin = Inches(0.9)
    section.header.paragraphs[0].text = f"SYNTHETIC   /   TRAINING COMMITTEE     •     {case}-MIN"
    document.add_heading(f"{programme} workshop", 0)
    document.add_paragraph(f"Planning minutes   |   {meeting}   |   Centre {case}")
    document.add_heading("Decision", 1)
    document.add_paragraph(
        f"The committee selected {topic} for the next practical assessment. "
        "Each group will have a separate session. The coordinator must check that "
        "the workshop has enough stations before confirming the timetable."
    )
    table = document.add_table(rows=0, cols=3)
    table.style = "Light Shading Accent 1"
    for row in [("Group", "Places", "Session date"), *groups]:
        for cell, value in zip(table.add_row().cells, row):
            cell.text = str(value)
    document.add_heading("Follow-up", 1)
    document.add_paragraph(
        f"Training must confirm the schedule by {deadline}. Quote {case}-IN in the reply. "
        "If a session is full, add new requests to the waiting list."
    )
    section.footer.paragraphs[0].text = "Fictional training centre   /   Meeting record"
    stream = BytesIO()
    document.save(stream)
    stream.seek(0)
    assert len(Document(stream).tables[0].rows) == len(groups) + 1
    return stream.getvalue()


def make_budget(case, programme, groups, rates):
    stream = BytesIO()
    book = xlsxwriter.Workbook(stream, {"in_memory": True})
    summary = book.add_worksheet("Summary")
    cost = book.add_worksheet("Costs")
    heading = book.add_format({"bg_color": "#164655", "font_color": "white", "bold": True})
    money = book.add_format({"num_format": '#,##0.00 "JOD"', "font_color": "#155C55"})
    for sheet in (summary, cost):
        sheet.hide_gridlines(2)
        sheet.set_column("A:D", 22)
        sheet.set_row(0, 26)
        sheet.freeze_panes(3, 0)
        sheet.merge_range("A1:D1", f"{case}-COST   /   Synthetic finance record   /   {programme}", heading)
    cost.write_row("A3", ["Group", "Places", "JOD per place", "Total JOD"], heading)
    total = 0
    for row, ((group, places, _), rate) in enumerate(zip(groups, rates), 4):
        cost.write_row(f"A{row}", [group, places])
        cost.write(f"C{row}", rate, money)
        cost.write_formula(f"D{row}", f"=B{row}*C{row}", money, places * rate)
        total += places * rate
    end = 3 + len(groups)
    cost.autofilter(f"A3:D{end}")
    summary.write("A3", "Cost estimate", heading)
    summary.write_formula("B3", f"=SUM(Costs!D4:D{end})", money, total)
    summary.write("A5", "Related letter")
    summary.write("B5", case + "-IN")
    summary.write("A6", "Access")
    summary.write("B6", "Finance only")
    book.close()
    stream.seek(0)
    with_book = load_workbook(stream, data_only=True)
    assert with_book["Summary"]["B3"].value == total
    with_book.close()
    return stream.getvalue(), total


def make_letter(page, case, programme, issued, deadline, groups, language, extended):
    ar = language == "ar"
    direction = "rtl" if ar else "ltr"
    rows = "".join(
        f"<tr><td dir='ltr'>{g}</td><td>{n}</td><td dir='ltr'>{day}</td></tr>"
        for g, n, day in groups
    )
    if ar:
        label = "الديوان / بيانات تجريبية"
        headings = ("المجموعة", "المقاعد", "تاريخ الجلسة")
        request = f"""<h1>طلب اعتماد برنامج {programme}</h1>
        <p>إلى منسق التدريب،</p>
        <p>يرجى مراجعة الجدول المرفق والتأكد من تخصيص محطة عمل لكل متدرب.
        إذا تجاوز عدد الطلبات سعة الورشة، تُسجل الطلبات الإضافية على قائمة الانتظار.</p>
        <p>آخر موعد للرد هو <bdi>{deadline}</bdi>. يرجى ذكر رقم الكتاب في الرد
        وتحديد أي مجموعة تحتاج إلى موعد بديل مع توضيح السبب.</p>
        <p>مرجع قرار اللجنة هو محضر الاجتماع <bdi>{case}-MIN</bdi>.</p>"""
        schedule = "جدول التقييم العملي"
        note = "إذا نُقلت جلستان إلى اليوم نفسه، يرجى التحقق من السعة قبل تأكيد الموعد."
    else:
        label = "DIWAN / SYNTHETIC"
        headings = ("Group", "Places", "Session date")
        request = f"""<h1>Approval request for {programme}</h1>
        <p>Dear training coordinator,</p>
        <p>Please review the attached schedule and reserve one workstation per trainee.
        Place any applicants beyond workshop capacity on the waiting list.</p>
        <p>Reply by <bdi>{deadline}</bdi>. Quote the letter reference and identify
        any groups that require a different date. Explain the reason for each change.</p>
        <p>Committee decision recorded in meeting minutes {case}-MIN.</p>"""
        schedule = "Practical assessment schedule"
        note = "If two sessions move to the same day, check capacity again before confirming."

    columns = "".join(f"<th>{title}</th>" for title in headings)
    pages = [request, f"<h1>{schedule}</h1><table><tr>{columns}</tr>{rows}</table><p>{note}</p>"]
    if extended:
        for index, (group, places, day) in enumerate(groups):
            room = 101 + (day.toordinal() + index) % 12
            assessors = (places + 7) // 8
            if ar:
                pages.append(f"""<h1>خطة جلسة المجموعة <bdi>{group}</bdi></h1>
                <p>{programme} | <bdi>{day}</bdi> | القاعة رقم {room}</p>
                <h2>تجهيز القاعة</h2>
                <p>يجهز المشرف {places} محطة عمل ويطابق أرقامها مع سجل الحضور.
                إذا تعطلت محطة، يسجل رقمها ويطلب بديلاً قبل استقبال المجموعة.</p>
                <h2>توزيع المتدربين</h2>
                <p>عدد المقيّمين المطلوب هو {assessors}. يتولى كل مقيّم متابعة ثمانية
                متدربين على الأكثر، ويوقّع على استماراتهم بعد انتهاء التقييم.</p>
                <h2>إغلاق الجلسة</h2>
                <p>يراجع المنسق مجموع الحضور والغياب مقابل العدد المسجل وهو {places}.
                يرفق قائمة الغائبين بطلب تحديد جلسة تعويضية ويحفظ نسخة في ملف المجموعة.</p>""")
            else:
                pages.append(f"""<h1>Session plan for group {group}</h1>
                <p>{programme} | {day} | Room {room}</p>
                <h2>Room preparation</h2>
                <p>Prepare {places} workstations and match their numbers to the attendance
                register. Record any faulty station and request a replacement before admission.</p>
                <h2>Assessment assignments</h2>
                <p>Required assessors: {assessors}. Assign up to eight trainees to each
                assessor. Each assessor signs the forms for their trainees after the session.</p>
                <h2>Closing the session</h2>
                <p>Check that attendance and absences add up to {places}. Attach the absence
                list to the request for a makeup session and file a copy with the group record.</p>""")

    sections = "".join(
        f"<section><header>{label} / <bdi>{case}-IN</bdi> / <bdi>{issued}</bdi>"
        f" / <bdi>{number} / {len(pages)}</bdi></header>{body}</section>"
        for number, body in enumerate(pages, 1)
    )
    page.set_content(f"""<html lang="{language}" dir="{direction}"><meta charset="utf-8"><style>
    @page {{size:A4;margin:22mm}}
    body {{font:15pt/1.6 Arial;color:#16344a;margin:0}}
    section + section {{break-before:page}}
    header {{font:bold 11pt Arial;color:#12625e;padding:12px 0;border-bottom:2px solid}}
    h1 {{font-size:23pt}} h2 {{font-size:17pt}} table {{width:100%;border-collapse:collapse}}
    td,th {{padding:10px;border-bottom:1px solid #aac}} th {{background:#d7eeec}}
    </style><body>{sections}</body></html>""")
    data = page.pdf(prefer_css_page_size=True, print_background=True)
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        assert len(doc) == len(pages) and groups[-1][0] in doc[1].get_text()
    return data


def build(output, batch, count):
    metadata, tests = [], []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        page = browser.new_page()
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            for i in range(count):
                case = f"LAB-{batch:03}-{i+1:03}"
                seed = batch * 101 + i
                en, ar, topic = PROGRAMS[seed % len(PROGRAMS)]
                meeting = date(2026, 1, 5) + timedelta(days=seed % 300)
                issued = meeting + timedelta(days=2)
                deadline = issued + timedelta(days=5 + seed % 12)
                groups = [(f"G{j+1}", 9 + (seed + 3*j) % 16, deadline + timedelta(days=7+j))
                          for j in range(3 + seed % 4)]
                rates = [15 + (seed + 7*j) % 40 for j in range(len(groups))]
                minutes = make_minutes(case, en, topic, meeting, deadline, groups)
                costs, total = make_budget(case, en, groups, rates)
                language = "ar" if i % 2 == 0 else "en"
                extended = i % 5 == 0
                programme = ar if language == "ar" else en
                letter = make_letter(page, case, programme, issued, deadline, groups, language, extended)
                if extended:
                    group, places, _ = groups[-1]
                    question = (f"كم عدد المقيّمين المطلوب للمجموعة {group} في {case}-IN؟"
                                if language == "ar" else
                                f"How many assessors are required for group {group} in {case}-IN?")
                    tests.append(dict(user="staff", question=question, expected=(places + 7) // 8,
                                      citation=f"{case}-IN p.{2 + len(groups)}"))
                files = [
                    ("IN", "DIWAN/Incoming", "pdf", language, "letter", issued, letter),
                    ("MIN", "Shared/Training/Minutes", "docx", "en", "minutes", meeting, minutes),
                    ("COST", "Shared/Finance/Restricted", "xlsx", "en", "estimate", meeting, costs),
                ]
                for suffix, folder, extension, language, kind, day, data in files:
                    key = f"{case}-{suffix}"
                    path = f"{folder}/{key}.{extension}"
                    archive.writestr(path, data)
                    metadata.append(dict(id=key, case_id=case, date=str(day), path=path,
                        source=folder.split("/")[0], title=f"كتاب {ar} / {case}" if language == "ar" else f"{en} {kind} / {case}",
                        type=kind, language=language, quality="digital", version=1,
                        status="issued" if suffix=="IN" else "approved" if suffix=="MIN" else "draft",
                        parent_id=None if suffix=="IN" else case+"-IN",
                        allowed_roles=["finance"] if suffix=="COST" else ROLES))
                for role, question, expected, citation in [
                    ("staff", f"When is the response to {case}-IN due?", str(deadline), "IN p.1"),
                    ("staff", f"كم مقعداً للمجموعة الأولى في {case}؟", groups[0][1], "IN p.2"),
                    ("reviewer", f"What practical topic was selected for {case}?", topic, "MIN Decision"),
                    ("finance", f"ما التكلفة التقديرية بالدينار للملف {case}؟", total, "COST Summary!B3"),
                    ("staff", f"What is the estimated cost for {case}?", "unavailable", None),
                ]:
                    tests.append(dict(user=role, question=question, expected=expected,
                                      citation=f"{case}-{citation}" if citation else None))
            for name, content in [("metadata.json",metadata), ("evaluation/answers.json",tests)]:
                archive.writestr(name, json.dumps(content, ensure_ascii=False, indent=2))
        browser.close()
    output.seek(0)
    with ZipFile(output) as result:
        assert result.testzip() is None
    print(f"{output.name} | {len(metadata)} source files | {len(tests)} checks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, default=1, help="Unique batch number, 1 to 999")
    parser.add_argument("--cases", type=int, default=20, help="Three linked files per case")
    args = parser.parse_args()
    if not 1 <= args.batch <= 999 or not 1 <= args.cases <= 999:
        parser.error("Batch and case count must be between 1 and 999")
    target = Path(f"CAVT_extra_{args.batch:03}.zip")
    if target.exists():
        parser.error("This batch exists. Choose a new --batch number.")
    print(f"Creating {target.resolve()} ...", flush=True)
    archive_file = target.open("x+b")
    try:
        with archive_file:
            build(archive_file, args.batch, args.cases)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
