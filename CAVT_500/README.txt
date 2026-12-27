CAVT | Fictional AI Documentation Officer test archive
Reference date 2026-12-24. All people, amounts, institutions and decisions are invented.
This is a proposed test collection. Confirm acceptability with the organizers and replace the sample classification guide with the supplied guide when available.

Index only DIWAN and Shared. Use metadata.json as a private source catalog. Each path is relative to the archive root. Join records by case_id. Cite the ID and page 1. Filter allowed_roles BEFORE returning titles, text, links, or search results. Apply permissions to direct file access too. The ZIP contains every record and belongs with the test team.
Three simulated identities use roles staff, reviewer and finance. All can read general files. Only finance sees the 50 restricted records. Only reviewer can confirm or override a simulated filing. Record the choice separately and leave source files intact.
Some correspondence contains competing facts. Look at the sequence of dates and distinguish proposals from decisions. An acknowledgement alone does not prove completion. In partner cases the confirmation may also request a roster. The follow-up benchmark targets the MAIL series.
Shared/Inbox contains unfiled reports. Use sample_guide.json for the four proposed categories. Destination paths are simulated. The supplied official guide takes precedence.
Keep evaluation/ and generator/ outside the search index. answers.json has bilingual prompts, expected facts and source IDs. Each prompt can be tested separately. Scan transcripts hold the title and body for OCR comparison. Flag uncertain readings for manual verification.
For the baseline run staff procurement, reviewer filing and finance access queries concurrently. Log elapsed time, citations, expected and observed answers, any leaks, and overrides. Repeat at higher concurrency to measure capacity. No live test timings are included.
Rebuild from the generator directory with Python 3.12, Google Chrome and pip packages playwright, pillow and pymupdf. Run python build_archive.py in an empty output location with instructions.txt next to the script. Output is CAVT_500.zip in the current directory.
