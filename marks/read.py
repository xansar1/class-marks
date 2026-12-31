"""Reads a mark list and turns it into one row per student, subject and test.

A mark that is missing or cannot be read stays empty. It is never counted as 0.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

ABSENT = {"", "-", "--", "a", "ab", "abs", "absent", "nan", "na", "n/a", "nil"}
SIZES = [10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90, 100, 120, 150, 180, 200, 300, 360, 400, 500, 720, 1000]
NOT_MARKS = r"\b(total|rank|percent\w*|average|avg|grade|result|phone|mobile|contact|whatsapp|sl|serial|sno|age|semester|sem|year|pin)\b|^unnamed|^s\.? ?no|%"
ROLES = {
    "name": r"\bname\b|^student$",
    "id": r"\b(admission|roll|register|reg|id|enrol\w*)\b",
    "batch": r"\b(batch|class|section|division|program\w*|course|stream|department)\b",
    "phone": r"\b(phone|mobile|contact|whatsapp)\b",
}


class NotAMarkList(ValueError):
    """The file cannot be used. The message is written for the teacher."""


@dataclass
class Columns:
    name: str | None = None
    id: str | None = None
    batch: str | None = None
    phone: str | None = None
    marks: list[str] = field(default_factory=list)


@dataclass
class MarkList:
    students: pd.DataFrame  # index: row number; label, name, id, batch, phone
    marks: pd.DataFrame  # student, subject, test, mark, out_of, pct
    problems: list[str]

    @property
    def subjects(self) -> list[str]:
        return list(dict.fromkeys(self.marks["subject"]))

    @property
    def tests(self) -> int:
        return int(self.marks["test"].max())


def _plain(column: str) -> str:
    return re.sub(r"[_\W]+", " ", str(column)).strip().lower()


def load(file, filename: str) -> pd.DataFrame:
    try:
        if filename.lower().endswith((".xlsx", ".xlsm")):
            table = pd.read_excel(file, dtype=str)
        else:
            table = pd.read_csv(file, dtype=str, encoding="utf-8-sig", skipinitialspace=True)
    except UnicodeDecodeError as error:
        raise NotAMarkList("This file is not saved as UTF-8. In Excel, choose Save As, then CSV UTF-8 or .xlsx.") from error
    except Exception as error:
        raise NotAMarkList("This file could not be opened. Save it as .csv or .xlsx and try again.") from error
    table.columns = [str(c).strip() for c in table.columns]
    table = table.dropna(how="all").reset_index(drop=True)
    if table.empty:
        raise NotAMarkList("The file has no students in it.")
    if len(table) > 5000:
        raise NotAMarkList("The file has more than 5,000 rows. Split it by class or batch.")
    if not table.columns.is_unique:
        raise NotAMarkList("Two columns have the same name. Give every column its own name.")
    return table


def _numbers(cells: pd.Series) -> pd.Series:
    return pd.to_numeric(cells.astype("string").str.strip(), errors="coerce").astype(float)


def _is_absent(cells: pd.Series) -> pd.Series:
    return cells.isna() | cells.astype("string").str.strip().str.lower().isin(ABSENT).fillna(True)


def guess_columns(table: pd.DataFrame) -> Columns:
    found = Columns()
    for role, pattern in ROLES.items():
        for column in table.columns:
            if column not in (found.name, found.id, found.batch) and re.search(pattern, _plain(column)):
                setattr(found, role, column)
                break
    used = {found.name, found.id, found.batch, found.phone}
    for column in table.columns:
        if column in used or re.search(NOT_MARKS, _plain(column)) or re.search(NOT_MARKS, column.lower()):
            continue
        if any(re.search(p, _plain(column)) for p in ROLES.values()):
            continue
        written = table[column][~_is_absent(table[column])]
        if len(written) and _numbers(written).notna().mean() >= 0.6:
            found.marks.append(column)
    return found


def guess_out_of(table: pd.DataFrame, columns: list[str]) -> int:
    """The smallest usual size that holds every mark. The teacher can change it."""
    top = max((_numbers(table[c]).max() for c in columns), default=0)
    return next((s for s in SIZES if s >= 50 and s >= (top if top == top else 0)), 1000)


def split_tests(columns: list[str]) -> dict[str, tuple[str, int]]:
    """'Physics 1', 'Physics 2' are two tests of Physics. A number that stands alone is part of the name."""
    parts = {}
    for column in columns:
        m = re.match(r"^(.*?)[\s_-]*(?:test|exam)?[\s_-]*(\d{1,2})$", column, re.I)
        subject = re.sub(r"[\s_-]+$", "", m[1]) if m else ""
        parts[column] = (subject, int(m[2])) if subject else (column, 1)
    groups: dict[str, list[int]] = {}
    for subject, number in parts.values():
        groups.setdefault(subject.lower(), []).append(number)
    out = {}
    for column, (subject, number) in parts.items():
        numbers = sorted(groups[subject.lower()])
        if len(numbers) > 1 and len(set(numbers)) == len(numbers):
            out[column] = (_title(subject), numbers.index(number) + 1)
        else:
            out[column] = (_title(column), 1)
    return out


def _title(text: str) -> str:
    text = re.sub(r"[_\s]+", " ", text).strip()
    return text.capitalize() if text.isupper() and len(text) > 4 else text


def build(table: pd.DataFrame, columns: Columns, out_of: float = 100, sizes: dict[str, float] | None = None) -> MarkList:
    if not columns.marks:
        raise NotAMarkList("No column with marks was found. Each subject needs its own column of numbers.")
    problems: list[str] = []
    text = lambda c: table[c].astype("string").str.strip().fillna("") if c else pd.Series("", index=table.index, dtype="string")  # noqa: E731
    students = pd.DataFrame({role: text(getattr(columns, role)) for role in ("name", "id", "batch", "phone")})
    label = students["name"].where(students["name"] != "", students["id"])
    label = label.where(label != "", "Row " + (table.index + 2).astype(str))
    twice = label.duplicated(keep=False)
    if twice.any():
        extra = students["id"].where(students["id"] != "", "row " + (table.index + 2).astype(str))
        label = label.where(~twice, label + " (" + extra + ")")
        if label.duplicated().any():
            label = label + " (row " + (table.index + 2).astype(str) + ")"
    students["label"] = label

    rows = []
    for column, (subject, test) in split_tests(columns.marks).items():
        full = float((sizes or {}).get(subject, out_of))
        mark = _numbers(table[column])
        unread = mark.isna() & ~_is_absent(table[column])
        outside = (mark < 0) | (mark > full)
        for i in table.index[unread | outside]:
            why = "is not a number" if unread[i] else f"is not between 0 and {full:g}"
            problems.append(f"{label[i]}, {column}: “{table[column][i]}” {why}. Left empty.")
        mark = mark.mask(outside)
        rows.append(pd.DataFrame({"student": table.index, "subject": subject, "test": test, "mark": mark, "out_of": full, "pct": mark / full * 100}))
    marks = pd.concat(rows, ignore_index=True)
    if marks["mark"].notna().sum() == 0:
        raise NotAMarkList("No marks could be read from the chosen columns.")
    return MarkList(students, marks, problems)
