import io
import math

import pandas as pd
import pytest
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from marks import insights, read, report


def make(text: str, **kw) -> read.MarkList:
    table = read.load(io.BytesIO(text.encode()), "x.csv")
    return read.build(table, read.guess_columns(table), kw.pop("out_of", 100), kw)


TWO = "Roll No,Name,Batch,Parent Phone,Physics 1,Physics 2,Maths 1,Maths 2,Total\n1,Anu,A,9876543210,80,60,70,50,260\n2,Binu,A,,30,35,45,AB,110\n3,Cinu,B,,90,92,88,90,360\n"


def test_columns_are_found_and_totals_are_not_marks():
    t = read.load(io.BytesIO(TWO.encode()), "x.csv")
    c = read.guess_columns(t)
    assert (c.name, c.id, c.batch, c.phone) == ("Name", "Roll No", "Batch", "Parent Phone")
    assert c.marks == ["Physics 1", "Physics 2", "Maths 1", "Maths 2"]


def test_absent_is_empty_and_never_zero():
    ml = make(TWO)
    s = insights.per_student(ml)
    assert s.loc[1, "average"] == pytest.approx((35 + 45) / 2)  # Maths falls back to the test that was written
    assert s.loc[1, "missed"] == ["Maths"] and not ml.problems


def test_change_uses_only_subjects_written_both_times():
    s = insights.per_student(make(TWO))
    assert s.loc[0, "change"] == -20 and s.loc[1, "change"] == 5
    assert "Down 20 points since the first test" in s.loc[0, "reasons"]
    assert s.loc[2, "reasons"] == []


def test_order_of_who_needs_help():
    assert list(insights.needs_help(insights.per_student(make(TWO)))["name"]) == ["Binu", "Anu"]


def test_bad_marks_are_reported_not_used():
    ml = make("Name,Physics\nAnu,150\nBinu,abc\nCinu,-4\nDinu,50\nEnu,70\nFinu,60\nGinu,55\nHinu,40\n")
    assert len(ml.problems) == 3 and ml.marks["mark"].notna().sum() == 5


def test_subjects_with_different_totals():
    ml = make("Name,Physics,Lab\nAnu,50,20\nBinu,100,10\n", Lab=20)
    assert insights.per_student(ml).loc[0, "average"] == 75


def test_number_alone_is_part_of_the_name():
    assert read.split_tests(["Class 10", "Paper 2"]) == {"Class 10": ("Class 10", 1), "Paper 2": ("Paper 2", 1)}
    assert read.split_tests(["PHYSICS_TEST", "Maths_3", "maths 1"])["Maths_3"] == ("Maths", 2)


def test_same_names_stay_apart():
    labels = make("Name,Roll,Physics\nAnu,1,50\nAnu,2,60\n").students["label"]
    assert list(labels) == ["Anu (1)", "Anu (2)"]


@pytest.mark.parametrize("text", ["", "Name\n", "Name,Batch\nAnu,A\n", "Name,Physics\nAnu,AB\n"])
def test_files_that_are_no_mark_list(text):
    with pytest.raises(read.NotAMarkList):
        make(text)


def test_excel_file():
    out = io.BytesIO()
    pd.DataFrame({"Name": ["Anu", "Binu"], "Physics": [50, None]}).to_excel(out, index=False)
    out.seek(0)
    t = read.load(out, "a.xlsx")
    ml = read.build(t, read.guess_columns(t))
    assert ml.marks["mark"].iloc[0] == 50 and math.isnan(ml.marks["mark"].iloc[1])


@pytest.mark.parametrize("phone,wanted", [("9876543210", "919876543210"), ("+91 98765 43210", "919876543210"), ("09876543210", "919876543210"), ("9876543210.0", "919876543210"), ("12345", None), ("", None)])
def test_phone(phone, wanted):
    assert insights.whatsapp_number(phone) == wanted


def test_report_has_a_page_per_student():
    ml = make(TWO)
    s = insights.per_student(ml)
    pages = PdfReader(io.BytesIO(report.make(ml, s, [0, 1, 2], "A & B <Centre>", 40, "See you"))).pages
    assert len(pages) == 3
    text = pages[0].extract_text()
    assert "Anu" in text and "60 / 100" in text and "20 points lower" in text and "A & B <Centre>" in text


def test_page_opens_with_the_example():
    app = AppTest.from_file("../app.py", default_timeout=60).run()
    assert not app.exception and [m.value for m in app.metric][0] == "48"


def test_dropout_page_opens_and_answers():
    app = AppTest.from_file("../views/who_leaves.py", default_timeout=60).run()
    assert not app.exception
    before = app.metric[3].value
    app.number_input[1].set_value(0).run()
    assert not app.exception and app.metric[3].value != before and int(app.metric[3].value.split()[0]) > 80


def test_plain_numbers_give_the_same_answer_as_the_trained_model():
    from dropout.estimate import REPORT, chance
    assert len(REPORT["check"]) == 20
    for c in REPORT["check"]:
        assert chance(c["student"]) == pytest.approx(c["p"], abs=1e-6)


def test_no_password_or_student_file_in_the_repository():
    import subprocess
    files = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split()
    assert not [f for f in files if "secrets" in f or (f.endswith((".csv", ".xlsx")) and f != "data/sample.csv")]


def test_report_names_the_older_test():
    ml = make(TWO)
    text = PdfReader(io.BytesIO(report.make(ml, insights.per_student(ml), [1], "", 40))).pages[0].extract_text()
    assert "45 / 100 (test 1)" in text
