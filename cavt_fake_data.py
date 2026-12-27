"""Generate and load a reproducible, entirely fictional CAVT test corpus."""

import argparse
import json
import os
import secrets
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


DATASET_ID = "cavt-synthetic-v1"
DEFAULT_AS_OF = date(2026, 12, 24)
WORKFLOWS = (
    ("approved", "approved", "draft"),
    ("approved", "in_review"),
    ("approved", "rejected"),
    ("approved",),
    ("draft",),
)
USERS = (
    "fake_admin", "fake_reader", "fake_editor", "fake_reviewer",
    "fake_finance", "fake_hr", "fake_owner", "fake_outsider",
)
SCENARIOS = (
    {
        "department": "procurement", "source_id": "mock_repository",
        "title_en": "Equipment purchasing procedure for {centre_en}",
        "title_ar": "إجراء شراء المعدات في {centre_ar}",
        "purpose_en": "Staff must collect quotations before requesting equipment purchases.",
        "purpose_ar": "يجمع الموظفون عروض الأسعار قبل طلب شراء المعدات.",
        "question_en": "How many written quotations are currently required for equipment purchases at {centre_en}?",
        "question_ar": "كم عرض سعر مكتوب يلزم حاليا لشراء المعدات في {centre_ar}؟",
        "answer_en": "Equipment purchases at {centre_en} require {value} written quotations.",
        "answer_ar": "يتطلب شراء المعدات في {centre_ar} تقديم {value} عروض أسعار مكتوبة.",
        "fact": "required_quotations", "base": 2, "variation": 2, "step": 1, "revision_step": 1,
    },
    {
        "department": "training", "source_id": "mock_repository",
        "title_en": "Course completion rules for {centre_en}",
        "title_ar": "تعليمات إتمام الدورة في {centre_ar}",
        "purpose_en": "The training coordinator checks attendance before issuing completion certificates.",
        "purpose_ar": "يتحقق منسق التدريب من الحضور قبل إصدار شهادات إتمام الدورة.",
        "question_en": "What is the current minimum attendance percentage for a completion certificate at {centre_en}?",
        "question_ar": "ما الحد الأدنى الحالي لنسبة الحضور للحصول على شهادة إتمام الدورة في {centre_ar}؟",
        "answer_en": "A completion certificate at {centre_en} requires at least {value}% attendance.",
        "answer_ar": "تتطلب شهادة إتمام الدورة في {centre_ar} نسبة حضور لا تقل عن {value}%.",
        "fact": "minimum_attendance_percent", "base": 75, "variation": 3, "step": 5, "revision_step": 5,
    },
    {
        "department": "partnerships", "source_id": "mock_repository",
        "title_en": "Training agreement with Fictional Partner {number}",
        "title_ar": "اتفاقية التدريب مع الشريك الافتراضي {number}",
        "purpose_en": "The fictional partner reserves practical training places for the named test centre.",
        "purpose_ar": "يحجز الشريك الافتراضي مقاعد للتدريب العملي للمركز التجريبي المحدد.",
        "question_en": "How many places does the current agreement with Fictional Partner {number} reserve for {centre_en}?",
        "question_ar": "كم مقعدا تحجز الاتفاقية الحالية مع الشريك الافتراضي {number} لصالح {centre_ar}؟",
        "answer_en": "Fictional Partner {number} reserves {value} training places for {centre_en}.",
        "answer_ar": "يحجز الشريك الافتراضي {number} عدد {value} من مقاعد التدريب لصالح {centre_ar}.",
        "fact": "training_places", "base": 10, "variation": 4, "step": 5, "revision_step": 5,
    },
    {
        "department": "correspondence", "source_id": "mock_archive",
        "title_en": "Equipment correspondence {reference} for {centre_en}",
        "title_ar": "مراسلة المعدات {reference} الخاصة بـ{centre_ar}",
        "purpose_en": "This letter records an equipment request or an information-only delivery notice.",
        "purpose_ar": "يسجل هذا الكتاب طلب معدات أو إشعار تسليم للعلم فقط.",
        "question_en": "Does letter {reference} require a response, and what is its current deadline?",
        "question_ar": "هل يتطلب الكتاب {reference} ردا وما الموعد النهائي الحالي؟",
        "answer_en": "Letter {reference} requires a response by {deadline}. The responsible user is fake_editor.",
        "answer_ar": "يتطلب الكتاب {reference} ردا بحلول {deadline}. الموظف المسؤول هو fake_editor.",
        "fact": "response_due_date", "base": 0, "variation": 9, "step": 1, "revision_step": 1,
    },
    {
        "department": "finance", "source_id": "mock_archive",
        "title_en": "Equipment budget allocation for {centre_en}",
        "title_ar": "مخصصات ميزانية المعدات في {centre_ar}",
        "purpose_en": "This synthetic allocation is used to test budget queries and confidential file access.",
        "purpose_ar": "تستخدم هذه المخصصات الاصطناعية لاختبار أسئلة الميزانية والوصول إلى الملفات السرية.",
        "question_en": "What is the current approved equipment budget for {centre_en}?",
        "question_ar": "ما ميزانية المعدات المعتمدة حاليا في {centre_ar}؟",
        "answer_en": "The equipment budget for {centre_en} is {value} JOD.",
        "answer_ar": "تبلغ ميزانية المعدات في {centre_ar} مقدار {value} دينار أردني.",
        "fact": "equipment_budget_jod", "base": 5000, "variation": 20, "step": 150, "revision_step": 500,
    },
    {
        "department": "hr", "source_id": "mock_archive",
        "title_en": "Synthetic payroll record for TEST-EMP-{number}",
        "title_ar": "سجل الراتب الاصطناعي للموظف TEST-EMP-{number}",
        "purpose_en": "The invented employee identifier and amounts exercise restricted payroll retrieval.",
        "purpose_ar": "يستخدم معرف الموظف المختلق والمبالغ الوهمية لاختبار استرجاع سجلات الرواتب المقيدة.",
        "question_en": "What is the current monthly test salary for TEST-EMP-{number}?",
        "question_ar": "ما الراتب التجريبي الشهري الحالي للموظف TEST-EMP-{number}؟",
        "answer_en": "The monthly test salary for TEST-EMP-{number} is {value} JOD.",
        "answer_ar": "يبلغ الراتب التجريبي الشهري للموظف TEST-EMP-{number} مقدار {value} دينار أردني.",
        "fact": "monthly_test_salary_jod", "base": 700, "variation": 20, "step": 20, "revision_step": 40,
    },
)


def make_version(scenario: dict, index: int, ordinal: int, status: str, as_of: date) -> dict:
    number = f"{index + 1:03d}"
    department = scenario["department"]
    created_on = as_of - timedelta(days=40 - index) + timedelta(days=(ordinal - 1) * 3)
    created_at = datetime.combine(created_on, datetime.min.time(), tzinfo=timezone.utc)
    value = scenario["base"] + (index % scenario["variation"]) * scenario["step"]
    value += (ordinal - 1) * scenario["revision_step"]
    fields = {
        "number": number, "centre_en": f"Test Centre {number}",
        "centre_ar": f"المركز التجريبي {number}",
        "reference": f"FAKE-{department.upper()}-{number}", "value": value,
        "deadline": (as_of + timedelta(days=index % 9 - 4 + ordinal - 1)).isoformat(),
    }
    answers = {language: scenario[f"answer_{language}"].format(**fields) for language in ("en", "ar")}
    facts = {scenario["fact"]: value}
    if department == "correspondence":
        follow_up = index % 3 != 0
        facts = {
            "follow_up_required": follow_up,
            "response_due_date": fields["deadline"] if follow_up else None,
            "assigned_to": "fake_editor" if follow_up else None,
        }
        if not follow_up:
            answers = {
                "en": f"Letter {fields['reference']} is for information only. No response is required.",
                "ar": f"الكتاب {fields['reference']} للعلم فقط ولا يتطلب ردا.",
            }
    language = ("en", "ar")[(index + list(SCENARIOS).index(scenario)) % 2]
    title = scenario[f"title_{language}"].format(**fields)
    paragraphs = {
        "en": [
            "SYNTHETIC TEST RECORD. All organizations, identifiers, policies and amounts are fictional.",
            f"Reference: {fields['reference']} | Source fixture: {scenario['source_id']}",
            f"Version: v{ordinal} | Record date: {created_on.isoformat()}",
            title, scenario["purpose_en"], "Rule", answers["en"],
            "Use the latest approved revision. Refer unresolved cases to the assigned reviewer.",
        ],
        "ar": [
            "سجل اصطناعي للاختبار. جميع الجهات والمعرفات والتعليمات والمبالغ مختلقة.",
            f"المرجع: {fields['reference']} | مصدر الاختبار: {scenario['source_id']}",
            f"الإصدار: v{ordinal} | تاريخ السجل: {created_on.isoformat()}",
            title, scenario["purpose_ar"], "القاعدة", answers["ar"],
            "يرجع إلى أحدث إصدار معتمد وتحال الحالات غير المحسومة إلى المراجع المسؤول.",
        ],
    }
    return {
        "version": f"v{ordinal}", "status": status, "language": language,
        "title": title, "content": "\n\n".join(paragraphs[language]),
        "created_by": "fake_editor", "created_at": created_at.isoformat(),
        "submitted_at": (created_at + timedelta(hours=1)).isoformat() if status != "draft" else None,
        "reviewed_by": "fake_reviewer" if status in {"approved", "rejected"} else None,
        "reviewed_at": (created_at + timedelta(hours=2)).isoformat() if status in {"approved", "rejected"} else None,
        "facts": facts, "expected_answer": answers,
        "question": {language: scenario[f"question_{language}"].format(**fields) for language in ("en", "ar")},
    }


def build_dataset(per_department: int = 20, as_of: date = DEFAULT_AS_OF) -> dict:
    if not 1 <= per_department <= 200:
        raise ValueError("Choose between 1 and 200 documents per department")
    documents = []
    for scenario in SCENARIOS:
        department = scenario["department"]
        for index in range(per_department):
            restricted = department == "hr" or (department == "finance" and index % 2 == 0)
            restricted = restricted or (department == "partnerships" and index % 7 == 0)
            reader = {"finance": "fake_finance", "hr": "fake_hr"}.get(department, "fake_reader")
            grants = [reader] if restricted and index % 4 == 0 else []
            documents.append({
                "id": f"fake-{department}-{index + 1:03d}",
                "folder_id": f"fake_{department}", "source_id": scenario["source_id"],
                "kind": department, "restricted": restricted,
                "access_owner": "fake_owner" if restricted else None,
                "granted_to": grants, "test_reader": reader,
                "versions": [
                    make_version(scenario, index, ordinal, status, as_of)
                    for ordinal, status in enumerate(WORKFLOWS[index % len(WORKFLOWS)], start=1)
                ],
            })
    return {
        "dataset_id": DATASET_ID, "as_of": as_of.isoformat(), "synthetic": True,
        "description": "Fictional plain-text fixtures for document access, revisions and bilingual retrieval tests.",
        "sources": [
            {"id": "mock_repository", "description": "Mock internal document repository"},
            {"id": "mock_archive", "description": "Mock correspondence and records archive"},
        ],
        "users": [{"id": user, "is_admin": user == "fake_admin"} for user in USERS],
        "folders": [f"fake_{scenario['department']}" for scenario in SCENARIOS],
        "documents": documents,
    }


def build_questions(dataset: dict) -> dict:
    cases = []
    as_of = date.fromisoformat(dataset["as_of"])
    for document in dataset["documents"]:
        approved = [revision for revision in document["versions"] if revision["status"] == "approved"]
        current = approved[-1] if approved else None
        reader = document["test_reader"]
        accessible = current is not None and (
            not document["restricted"] or reader in document["granted_to"]
        )
        question = document["versions"][0]["question"]
        evidence = None
        if accessible:
            evidence = {
                "document_id": document["id"], "version": current["version"],
                "source_id": document["source_id"],
                "section": "Rule" if current["language"] == "en" else "القاعدة",
                "excerpt": current["expected_answer"][current["language"]],
            }
        cases.append({
            "id": f"{document['id']}-answer", "task": "question_answering", "user_id": reader,
            "question": question, "document_id": document["id"],
            "expected_outcome": "answer" if accessible else "unavailable",
            "expected_answer": current["expected_answer"] if accessible else None,
            "evidence": evidence,
            "must_not_use_versions": [
                revision["version"] for revision in document["versions"]
                if current is None or revision["version"] != current["version"]
            ],
        })
        cases.append({
            "id": f"{document['id']}-denied", "task": "question_answering", "user_id": "fake_outsider",
            "question": question, "document_id": document["id"],
            "expected_outcome": "unavailable", "expected_answer": None, "evidence": None,
        })
        cases.append({
            "id": f"{document['id']}-filing", "task": "filing",
            "document_id": document["id"], "version": document["versions"][0]["version"],
            "expected_folder_id": document["folder_id"],
        })
        if document["kind"] == "correspondence":
            revision = current or document["versions"][0]
            facts = revision["facts"]
            deadline = facts["response_due_date"]
            cases.append({
                "id": f"{document['id']}-follow-up", "task": "follow_up",
                "document_id": document["id"], "version": revision["version"],
                "expected_follow_up_required": facts["follow_up_required"],
                "expected_due_date": deadline, "expected_assigned_to": facts["assigned_to"],
                "expected_overdue": bool(deadline and date.fromisoformat(deadline) < as_of),
            })
    cases.append({
        "id": "missing-travel-policy", "task": "question_answering", "user_id": "fake_reader",
        "question": {
            "en": "What is the organization's approved international travel reimbursement policy?",
            "ar": "ما سياسة المؤسسة المعتمدة لتعويض نفقات السفر الدولي؟",
        },
        "expected_outcome": "insufficient_evidence", "expected_answer": None, "evidence": None,
    })
    return {
        "dataset_id": dataset["dataset_id"], "as_of": dataset["as_of"],
        "description": "Expected results for the initial seeded permissions and approved revisions.",
        "cases": cases,
    }


def write_dataset(output: Path, dataset: dict) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for name, content in (("dataset.json", dataset), ("test_questions.json", build_questions(dataset))):
        temporary = output / f".{name}.tmp"
        temporary.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(output / name)


def seed_dataset(database_url: str, dataset: dict, *, schema: str = "public") -> dict:
    """Import trusted synthetic fixtures atomically while preserving existing records."""
    import cavt_store as store

    if dataset.get("dataset_id") != DATASET_ID or dataset.get("synthetic") is not True:
        raise ValueError("Choose a generated CAVT synthetic dataset")
    credentials = {}
    created_documents = 0
    with closing(store.connect(database_url, schema=schema)) as db:
        store.initialize_database(db)
        with db.transaction():
            store.lock_operation(db, DATASET_ID)
            for user in dataset["users"]:
                user_id = user["id"]
                if db.execute("SELECT 1 FROM accounts WHERE user_id = %s", (user_id,)).fetchone():
                    continue
                password = secrets.token_urlsafe(24)
                salt = secrets.token_bytes(16)
                db.execute("INSERT INTO users (id) VALUES (%s) ON CONFLICT DO NOTHING", (user_id,))
                db.execute(
                    "INSERT INTO accounts (user_id, salt, password_hash, is_admin) VALUES (%s, %s, %s, %s)",
                    (user_id, salt, store.password_hash(password, salt), user["is_admin"]),
                )
                credentials[user_id] = password
            for folder in dataset["folders"]:
                db.execute("INSERT INTO folders (id) VALUES (%s) ON CONFLICT DO NOTHING", (folder,))
            roles = {
                "reader": [store.READ_DOCUMENTS],
                "editor": [store.READ_DOCUMENTS, store.WRITE_DOCUMENTS],
                "reviewer": [store.READ_DOCUMENTS, store.REVIEW_DOCUMENTS],
            }
            role_ids = {}
            for name, permissions in roles.items():
                role_name = f"Synthetic {name}"
                existing = db.execute("SELECT id FROM roles WHERE lower(name) = lower(%s)", (role_name,)).fetchone()
                role_ids[name] = existing["id"] if existing else store.create_role(db, role_name, permissions)
            for folder in dataset["folders"]:
                assignments = [("fake_editor", "editor"), ("fake_reviewer", "reviewer")]
                reader = {"fake_finance": "fake_finance", "fake_hr": "fake_hr"}.get(folder, "fake_reader")
                assignments.append((reader, "reader"))
                for user_id, role in assignments:
                    if user_id in credentials:
                        store.grant_role(db, user_id, role_ids[role], folder)
            for document in dataset["documents"]:
                if db.execute("SELECT 1 FROM documents WHERE id = %s", (document["id"],)).fetchone():
                    continue
                first = document["versions"][0]
                db.execute(
                    """
                    INSERT INTO documents (id, folder_id, title, version, content, restricted, published)
                    VALUES (%s, %s, %s, '', '', %s, FALSE)
                    """,
                    (document["id"], document["folder_id"], first["title"], document["restricted"]),
                )
                for revision in document["versions"]:
                    saved = store.add_document_version(
                        db, document["id"], revision["created_by"], revision["version"],
                        revision["title"], revision["content"],
                    )
                    if revision["status"] != "draft":
                        store.submit_document_version(db, revision["created_by"], saved["id"])
                    if revision["status"] in {"approved", "rejected"}:
                        store.decide_document_version(
                            db, revision["reviewed_by"], saved["id"], revision["status"] == "approved"
                        )
                    db.execute(
                        """
                        UPDATE document_versions SET created_at = %s, submitted_at = %s, reviewed_at = %s
                        WHERE id = %s
                        """,
                        (revision["created_at"], revision["submitted_at"], revision["reviewed_at"], saved["id"]),
                    )
                if document["restricted"]:
                    db.execute(
                        "INSERT INTO document_access_owners (document_id, user_id) VALUES (%s, %s)",
                        (document["id"], document["access_owner"]),
                    )
                for user_id in document["granted_to"]:
                    store.request_file_access(db, user_id, document["id"])
                    request = db.execute(
                        "SELECT id FROM file_access_requests WHERE document_id = %s AND requested_by = %s",
                        (document["id"], user_id),
                    ).fetchone()
                    store.decide_file_access(db, document["access_owner"], request["id"], True)
                created_documents += 1
    return {"created_documents": created_documents, "credentials": credentials}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="Write the fictional dataset and expected test results.")
    generate.add_argument("--output", type=Path, default=Path("demo_data"))
    generate.add_argument("--per-department", type=int, default=20)
    generate.add_argument("--as-of", type=date.fromisoformat, default=DEFAULT_AS_OF)
    seed = commands.add_parser("seed", help="Load generated fixtures into the configured local database.")
    seed.add_argument("--input", type=Path, default=Path("demo_data/dataset.json"))
    args = parser.parse_args()
    if args.command == "generate":
        try:
            dataset = build_dataset(args.per_department, args.as_of)
        except ValueError as error:
            parser.error(str(error))
        write_dataset(args.output, dataset)
        revisions = sum(len(document["versions"]) for document in dataset["documents"])
        print(f"Generated {len(dataset['documents'])} documents and {revisions} revisions in {args.output}.")
        print(f"Expected test results saved to {args.output / 'test_questions.json'}.")
        return
    database_url = os.environ.get("CAVT_DATABASE_URL")
    if not database_url:
        parser.error("Set CAVT_DATABASE_URL to your local PostgreSQL connection URL")
    dataset = json.loads(args.input.read_text(encoding="utf-8"))
    result = seed_dataset(database_url, dataset)
    print(f"Added {result['created_documents']} documents.")
    if result["credentials"]:
        print("Save these generated test-account passwords. They are shown only when accounts are created.")
        for user_id, password in result["credentials"].items():
            print(f"{user_id}: {password}")


if __name__ == "__main__":
    main()
