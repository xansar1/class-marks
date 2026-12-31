"""The trained model as plain numbers from report.json, so the page needs no machine learning package."""
import json
import math
from pathlib import Path

REPORT = json.loads(Path(__file__).with_name("report.json").read_text())


def chance(student: dict) -> float:
    """Of 1, how many like this student had left by the end. `grade` is None when nothing was passed."""
    w = REPORT["weights"]
    total = w["start"] + w["courses"][student["course"]]
    for n in w["numbers"]:
        value = student[n["name"]]
        total += ((n["fill"] if value is None else value) - n["mean"]) / n["sd"] * n["weight"]
    none = w["no_grade"]
    total += ((student["grade"] is None) - none["mean"]) / none["sd"] * none["weight"]
    return 1 / (1 + math.exp(-total))
