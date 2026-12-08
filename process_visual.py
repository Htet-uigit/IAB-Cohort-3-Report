

import json
import re
from pathlib import Path

import pandas as pd

path = Path("visual.ipynb")
nb = json.loads(path.read_text(encoding="utf-8"))

new_source = [
    "import matplotlib.pyplot as plt\n",
    "\n",
    "# Strip Burmese/Myanmar text and parenthetical notes from chart labels.\n",
    "# Burmese/Myanmar script: Unicode U+1000-U+109F.\n",
    "\n",
    "\n",
    "def clean_label(label):\n",
    "    # Remove Burmese text and parenthetical annotations for chart display.\n",
    "    text = str(label)\n",
    "    if \"(\" in text:\n",
    "        text = text.split(\"(\", 1)[0]\n",
    "    text = \"\".join(ch for ch in text if not (0x1000 <= ord(ch) <= 0x109F))\n",
    "    return \" \".join(text.split()).strip()\n",
    "\n",
    "\n",
    "age_column = next(\n",
    "    (column for column in data.columns if str(column).startswith(\"Age Range\")),\n",
    "    None,\n",
    ")\n",
    "if age_column is None:\n",
    "    raise KeyError(\"Could not find the 'Age Range' column.\")\n",
    "\n",
    "age = data[age_column].fillna(\"Missing\").astype(str).str.strip()\n",
    "age = age.replace(\"\", \"Missing\")\n",
    "age_counts = age.value_counts()\n",
    "\n",
    "age_priority = [\"under 18\", \"18 - 24\", \"25 - 30\", \"31 - 35\", \"36 or above\"]\n",
    "\n",
    "\n",
    "def rank_index(value):\n",
    "    for i, prefix in enumerate(age_priority):\n",
    "        if value.casefold().startswith(prefix):\n",
    "            return i\n",
    "    return len(age_priority)\n",
    "\n",
    "\n",
    "age_order = sorted(age_counts.index, key=rank_index)\n",
    "\n",
    "age_summary = (\n",
    "    age_counts.reindex(age_order)\n",
    "    .rename(\"Participants\")\n",
    "    .to_frame()\n",
    ")\n",
    "age_summary[\"Percent\"] = (age_summary[\"Participants\"] / len(data) * 100).round(1)\n",
    "\n",
    "# Clean the index used for bar/tick labels so Burmese text is not plotted.\n",
    "age_summary.index = age_summary.index.map(clean_label)\n",
    "age_summary.index.name = None\n",
    "\n",
    "fig, ax = plt.subplots(figsize=(9, 5))\n",
    "bars = ax.bar(age_summary.index, age_summary[\"Participants\"], color=\"steelblue\")\n",
    "ax.bar_label(bars, padding=3)\n",
    "ax.set(\n",
    "    title=\"Participants by Age Range\",\n",
    "    xlabel=\"Age range\",\n",
    "    ylabel=\"Participants\",\n",
    ")\n",
    "ax.tick_params(axis=\"x\", rotation=25, labelsize=9)\n",
    "for tick in ax.get_xticklabels():\n",
    "    tick.set_horizontalalignment(\"right\")\n",
    "plt.tight_layout()\n",
    "plt.show()\n",
    "\n",
    "age_summary",
]

target_id = "73dfa14a"
for cell in nb["cells"]:
    if cell.get("id") == target_id:
        cell["source"] = new_source
        break
else:
    raise SystemExit(f"Cell with id {target_id!r} not found")

path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Refactored notebook cell id={target_id!r}")

# ---- Validate the new cell ----
src = "".join(new_source)
compile(src, "visual.ipynb cell 73dfa14a", "exec")
print("Cell source compiles OK")

head = src.split("fig, ax = plt.subplots", 1)[0]
ns = {"pd": pd, "__name__": "__validate__"}
ns["data"] = pd.DataFrame({
    "Age Range: (အသက်အပိုင်းအခြား)": [
        "Under 18 (၁၈ နှစ်)",
        "18 - 24",
        "25 - 30",
        "31 - 35",
        "36 or above (၃၆ နှစ်)",
        "18 - 24",
        None,
    ]
})
exec(head, ns)
summary = ns["age_summary"]
print("Computed age_summary:")
print(summary.to_string())

myanmar = re.compile(r"[\u1000-\u109F]")
offenders = [str(i) for i in summary.index if myanmar.search(str(i))]
assert not offenders, f"Burmese text still present in index: {offenders}"
print("Index labels (drive bar labels):", list(summary.index))
print("VALIDATION PASSED: no Burmese text remains in chart/index labels")
