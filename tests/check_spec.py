"""Check the planning baseline with only the Python standard library."""

import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
for doc in root.rglob("*.md"):
    if any(part.startswith(".") for part in doc.relative_to(root).parts):
        continue
    body = doc.read_text()
    for link in re.findall(r"\]\(([^)]+\.md)\)", body):
        assert (doc.parent / link).is_file(), (doc, link)
    for example in re.findall(r"```json\n(.*?)```", body, re.DOTALL):
        json.loads(example)

for number in range(1, 12):
    path = root / f"specifications/milestones/M{number}.md"
    body = path.read_text()
    for task in range(1, 4):
        assert body.count(f"] M{number}.{task} — ") == 1, path
    assert body.count("Acceptance — ") >= 3 and "## Exit check" in body, path
print("11 milestones, 33 baseline tasks, Markdown links and JSON examples checked")
