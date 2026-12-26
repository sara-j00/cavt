"""Add the 10 extra documents as a third data set. Run once from ~/cavt:
   python add_docs.py /path/to/dummy_data.zip
"""
import json
import sys
import zipfile
from pathlib import Path

target = Path("generated/CAVT_extra_003")
with zipfile.ZipFile(sys.argv[1]) as z:
    z.extractall(target)

cards = json.loads((target / "cards.json").read_text(encoding="utf-8"))
for card in cards:
    restricted = card["confidentiality"] == "Restricted"
    card["allowed_roles"] = ["finance"] if restricted else ["staff", "reviewer", "finance"]
    card["status"] = card["status"].lower()
    card["case_id"] = card["id"]
    card["path"] = card["file_path"]
(target / "metadata.json").write_text(
    json.dumps(cards, ensure_ascii=False, indent=2), encoding="utf-8")
(target / "evaluation").mkdir(exist_ok=True)
(target / "evaluation" / "answers.json").write_text("[]", encoding="utf-8")


def patch(name, old, new):
    path = Path(name)
    code = path.read_text(encoding="utf-8")
    if new in code:
        return
    if old not in code:
        sys.exit(f"Couldn't update {name}. Send me this message.")
    path.write_text(code.replace(old, new, 1), encoding="utf-8")


# Teach the search to read .txt files
patch("ai_search.py", '    if path.suffix == ".pdf":',
      '    if path.suffix == ".txt":\n'
      '        return [("document", path.read_text(encoding="utf-8"))]\n'
      '    if path.suffix == ".pdf":')
# Teach the answers to handle versions
patch("answer.py", "- Mention when a source is a draft.",
      "- Mention when a source is a draft. For current rules use the approved\n"
      "  version, not a draft or superseded one.")

Path("vectors.npy").unlink(missing_ok=True)
print(f"Added {len(cards)} documents. Now run: python ai_search.py")
