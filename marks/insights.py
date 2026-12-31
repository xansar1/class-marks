"""What the marks say. Every flag is a rule a teacher can check by hand; nothing is predicted."""
from __future__ import annotations

import pandas as pd

from .read import MarkList


def latest(ml: MarkList) -> pd.DataFrame:
    """Per student and subject: the newest test that was written."""
    written = ml.marks.dropna(subset=["pct"]).sort_values("test")
    return written.groupby(["student", "subject"], as_index=False, sort=False).last()


def change(ml: MarkList) -> pd.Series:
    """Newest test minus first test in percentage points, over the subjects written both times."""
    if ml.tests < 2:
        return pd.Series(dtype=float)
    wide = ml.marks.pivot(index=["student", "subject"], columns="test", values="pct")
    return (wide[ml.tests] - wide[1]).dropna().groupby("student").mean()


def per_student(ml: MarkList, passing: float = 40, drop: float = 10) -> pd.DataFrame:
    now = latest(ml)
    out = ml.students.copy()
    out["average"] = now.groupby("student")["pct"].mean()
    failed = now[now["pct"] < passing].sort_values("pct")
    out["below"] = failed.groupby("student")["subject"].agg(list)
    out["below"] = out["below"].apply(lambda v: v if isinstance(v, list) else [])
    newest = ml.marks[ml.marks["test"] == ml.marks.groupby("subject")["test"].transform("max")]
    out["missed"] = newest[newest["pct"].isna()].groupby("student")["subject"].agg(list)
    out["missed"] = out["missed"].apply(lambda v: v if isinstance(v, list) else [])
    out["change"] = change(ml).reindex(out.index)

    def reasons(row) -> list[str]:
        said = []
        if row["below"]:
            said.append(f"Below {passing:g}% in " + ", ".join(row["below"]))
        if row["change"] <= -drop:
            said.append(f"Down {-row['change']:.0f} points since the first test")
        if row["missed"]:
            said.append("No mark for " + ", ".join(row["missed"]))
        return said

    out["reasons"] = out.apply(reasons, axis=1)
    return out


def needs_help(students: pd.DataFrame) -> pd.DataFrame:
    """Most subjects below the pass mark first, then the lowest average."""
    found = students[students["reasons"].str.len() > 0].copy()
    found["count"] = found["below"].str.len()
    return found.sort_values(["count", "average"], ascending=[False, True], na_position="last").drop(columns="count")


def per_subject(ml: MarkList, passing: float = 40) -> pd.DataFrame:
    now = latest(ml)
    out = now.groupby("subject")["pct"].agg(average="mean", written="count")
    out["below"] = (now["pct"] < passing).groupby(now["subject"]).sum()
    return out.reindex(ml.subjects)


def per_batch(ml: MarkList, students: pd.DataFrame, passing: float = 40) -> pd.DataFrame:
    named = students[students["batch"] != ""]
    out = named.groupby("batch").agg(students=("average", "size"), average=("average", "mean"), helped=("below", lambda b: int((b.str.len() > 0).sum())))
    now = latest(ml).merge(named["batch"], left_on="student", right_index=True)
    return out.join(now.pivot_table(index="batch", columns="subject", values="pct").reindex(columns=ml.subjects)).sort_values("average", ascending=False)


def whatsapp_number(phone: str) -> str | None:
    """An Indian mobile number as WhatsApp wants it, or None when it does not look like one."""
    digits = "".join(c for c in str(phone).removesuffix(".0") if c.isdigit()).lstrip("0")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return "91" + digits if len(digits) == 10 and digits[0] in "6789" else None
