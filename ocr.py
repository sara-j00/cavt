"""Read the photos in scans/ with OpenAI and add them to the search. Run from ~/cavt."""
import base64
import json
from pathlib import Path

from openai import OpenAI

from answer import MODEL

PROMPT = """Copy the text in this image exactly, in its original language.
Don't translate, correct or add anything. Write [unclear] for any word or
number you can't read with confidence. Return only the text."""

target = Path("generated/CAVT_extra_004")
(target / "docs").mkdir(parents=True, exist_ok=True)
(target / "evaluation").mkdir(exist_ok=True)
(target / "evaluation" / "answers.json").write_text("[]", encoding="utf-8")

client = OpenAI()
cards = []
images = sorted(p for p in Path("scans").iterdir()
                if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
for number, image in enumerate(images, 1):
    kind = "png" if image.suffix.lower() == ".png" else "jpeg"
    data = base64.b64encode(image.read_bytes()).decode()
    response = client.responses.create(
        model=MODEL,
        input=[{"role": "user", "content": [
            {"type": "input_text", "text": PROMPT},
            {"type": "input_image", "image_url": f"data:image/{kind};base64,{data}"},
        ]}],
    )
    text = response.output_text.strip()
    doc_id = f"SCAN-{number:03}"
    (target / "docs" / f"{doc_id}.txt").write_text(text, encoding="utf-8")
    cards.append({
        "id": doc_id, "case_id": doc_id, "title": f"Scanned page {image.name}",
        "date": "2026-12-27", "path": f"docs/{doc_id}.txt", "source": "Shared",
        "type": "scan", "language": "ar" if any("\u0600" <= c <= "\u06ff" for c in text) else "en", "quality": "scanned", "version": 1,
        "status": "issued", "parent_id": None,
        "allowed_roles": ["staff", "reviewer", "finance"],
    })
    print(f"\n== {image.name} -> {doc_id}\n{text}")

(target / "metadata.json").write_text(
    json.dumps(cards, ensure_ascii=False, indent=2), encoding="utf-8")
Path("vectors.npy").unlink(missing_ok=True)
print(f"\nAdded {len(cards)} scans. Check the text, then run: python ai_search.py")
