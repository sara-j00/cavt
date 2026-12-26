"""Load the generated documents, search them by role, and score the search.

python ai_search.py          score against evaluation/answers.json
python ai_search.py ask      type your own questions
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

SETS = sorted(p for p in Path("generated").glob("CAVT_extra_*") if p.is_dir())
ID_PATTERN = re.compile(r"LAB-\d{3}-\d{3}(?:-(?:IN|MIN|COST))?")


def read_pieces(path):
    """Return (location, text) pairs for one file."""
    if path.suffix == ".txt":
        return [("document", path.read_text(encoding="utf-8"))]
    if path.suffix == ".pdf":
        return [(f"p.{n}", page.extract_text() or "")
                for n, page in enumerate(PdfReader(path).pages, 1)]
    if path.suffix == ".docx":
        doc = Document(path)
        lines = [p.text for p in doc.paragraphs]
        lines += [" | ".join(c.text for c in row.cells)
                  for table in doc.tables for row in table.rows]
        return [("document", "\n".join(lines))]
    if path.suffix == ".xlsx":
        values = load_workbook(path, data_only=True)
        raw = load_workbook(path)
        pieces = []
        for sheet in raw.worksheets:
            cells = []
            for row in sheet.iter_rows():
                for cell in row:
                    value = values[sheet.title][cell.coordinate].value
                    value = cell.value if value is None else value
                    if value is not None:
                        cells.append(f"{cell.coordinate}: {value}")
            pieces.append((sheet.title, "\n".join(cells)))
        return pieces
    raise ValueError(f"Unknown file type: {path}")


def load_pieces():
    pieces = []
    for folder in SETS:
        cards = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        for card in cards:
            for location, text in read_pieces(folder / card["path"]):
                if not text.strip():
                    print("No text (scanned?):", card["id"], location)
                    continue
                pieces.append({"card": card, "location": location,
                               "text": f'{card["id"]} | {card["title"]}\n{text}'})
    return pieces


def search(question, role, pieces, vectors, model, top=3):
    # 1. Permissions first: never score what the user can't see.
    allowed = [i for i, p in enumerate(pieces) if role in p["card"]["allowed_roles"]]
    # 2. If the question names a file or case number, stay inside it.
    match = ID_PATTERN.search(question)
    if match:
        wanted = match.group()[:11]  # whole case
        allowed = [i for i in allowed
                   if wanted in (pieces[i]["card"]["id"], pieces[i]["card"]["case_id"])]
    if not allowed:
        return []
    # 3. Rank by meaning.
    scores = vectors[allowed] @ model.encode(question, normalize_embeddings=True)
    return [pieces[allowed[i]] for i in np.argsort(scores)[::-1][:top]]


def main():
    if not SETS:
        sys.exit("Run this from the cavt folder (the one that contains 'generated').")
    pieces = load_pieces()
    print(f"{len(pieces)} pieces loaded. Creating embeddings (slow on a laptop)...")
    model = SentenceTransformer("BAAI/bge-m3")
    cache = Path("vectors.npy")
    if cache.exists():
        vectors = np.load(cache)
    else:
        vectors = model.encode([p["text"] for p in pieces], normalize_embeddings=True,
                               batch_size=8, show_progress_bar=True)
        np.save(cache, vectors)

    if "ask" in sys.argv:
        while question := input("\nQuestion (Enter to quit): ").strip():
            role = input("Role (staff / reviewer / finance): ").strip()
            for p in search(question, role, pieces, vectors, model):
                print(f'--- {p["card"]["id"]} {p["location"]}\n{p["text"][:300]}')
        return

    found = total = leaks = blocked_total = 0
    misses = []
    for folder in SETS:
        tests = json.loads((folder / "evaluation" / "answers.json").read_text(encoding="utf-8"))
        for test in tests:
            results = search(test["question"], test["user"], pieces, vectors, model)
            if test["citation"] is None:
                blocked_total += 1
                leaks += any(p["card"]["type"] == "estimate" for p in results)
                continue
            total += 1
            wanted = test["citation"].split()[0]
            if any(p["card"]["id"] == wanted for p in results):
                found += 1
            else:
                misses.append(test["question"])
    print(f"Right document in top 3: {found}/{total}")
    print(f"Restricted files shown when they shouldn't be: {leaks}/{blocked_total}")
    for question in misses[:10]:
        print("Missed:", question)


if __name__ == "__main__":
    main()