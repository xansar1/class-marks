from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from look import DOT, GRID, INK, RED, TEXT, esc, page, show
from marks import insights, read, report

SAMPLE = Path(__file__).parents[1] / "data" / "sample.csv"


def safe_csv(table: pd.DataFrame) -> bytes:
    """A name that starts like a formula must not run when the file is opened in Excel."""
    guard = lambda v: "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" else v  # noqa: E731
    return table.map(guard).to_csv(index=False).encode("utf-8-sig")


@st.cache_data(show_spinner=False, max_entries=1)
def sample() -> pd.DataFrame:
    return read.load(SAMPLE, SAMPLE.name)


page("Class marks", "Put in the mark list. See who needs help, in which subject, and make a report for every parent.")

left, right = st.columns([3, 2], gap="large", vertical_alignment="center")
file = left.file_uploader("Mark list (.csv or .xlsx)", type=["csv", "xlsx"], help="One row per student, one column per subject. For several tests write Physics 1, Physics 2, Physics 3.")
right.download_button("Download an example list", SAMPLE.read_bytes(), "example-marks.csv", "text/csv", icon=":material/download:")
right.caption("The list is used only while this page is open. It is not saved. Ask your centre before you upload real students to a public website.")

try:
    table = read.load(file, file.name) if file else sample()
except read.NotAMarkList as error:
    st.error(str(error))
    st.stop()
if not file:
    st.info("You are looking at an example. These 48 students do not exist.", icon=":material/info:")

guess = read.guess_columns(table)
key = f"{file.file_id if file else 'sample'}"
with st.expander("Columns and pass mark", expanded=not guess.marks, icon=":material/tune:"):
    names = list(table.columns)
    pick = lambda where, label, value, k: where.selectbox(label, [None, *names], index=names.index(value) + 1 if value else 0, format_func=lambda c: c or "None", key=f"{k}-{key}")  # noqa: E731
    a, b, c, d = st.columns(4)
    columns = read.Columns(pick(a, "Name", guess.name, "name"), pick(b, "Number", guess.id, "id"), pick(c, "Batch or class", guess.batch, "batch"), pick(d, "Parent's phone", guess.phone, "phone"))
    columns.marks = st.multiselect("Columns with marks", names, default=guess.marks, key=f"marks-{key}")
    a, b, c = st.columns(3)
    out_of = a.number_input("Marks are out of", 1, 1000, read.guess_out_of(table, columns.marks), key=f"full-{key}")
    passing = b.number_input("Pass mark, %", 1, 100, 40)
    drop = c.number_input("Tell me about a fall of, points", 1, 100, 10, help="Newest test compared with the first test")
    subjects = list(dict.fromkeys(s for s, _ in read.split_tests(columns.marks).values()))
    if len(subjects) > 1:
        sizes = st.data_editor(pd.DataFrame({"Subject": subjects, "Out of": float(out_of)}), disabled=["Subject"], hide_index=True, width=360, key=f"sizes-{key}-{out_of}-{len(subjects)}",
                               column_config={"Out of": st.column_config.NumberColumn(min_value=1, max_value=1000, format="%g", help="Change it when a subject has a different total")})
        sizes = {s: v for s, v in zip(sizes["Subject"], sizes["Out of"]) if v and v == v}
    else:
        sizes = {}

try:
    ml = read.build(table, columns, out_of, sizes)
except read.NotAMarkList as error:
    st.error(str(error))
    st.stop()

if ml.problems:
    with st.expander(f"Marks that could not be used: {len(ml.problems)}", icon=":material/warning:"):
        st.write("\n".join(f"- {esc(p)}" for p in ml.problems[:50]))
        if len(ml.problems) > 50:
            st.caption(f"And {len(ml.problems) - 50} more.")

st.caption(f"Marks are counted out of {out_of}{' (some subjects differ)' if any(v != out_of for v in sizes.values()) else ''}. The pass mark is {passing}%. You can change both under “Columns and pass mark”.")

batches = sorted(b for b in ml.students["batch"].unique() if b)
if len(batches) > 1:
    chosen = st.pills("Show", batches, selection_mode="multi", default=batches, key=f"batches-{key}")
    if not chosen:
        st.warning("Choose at least one batch.")
        st.stop()
    if len(chosen) < len(batches):
        keep = ml.students.index[ml.students["batch"].isin(chosen)]
        ml = read.MarkList(ml.students.loc[keep], ml.marks[ml.marks["student"].isin(keep)], ml.problems)
        if ml.marks["pct"].notna().sum() == 0:
            st.warning("These batches have no marks.")
            st.stop()

students = insights.per_student(ml, passing, drop)
helped = insights.needs_help(students)
by_subject = insights.per_subject(ml, passing)
now = insights.latest(ml)

row = st.container(horizontal=True, gap="small")
row.metric("Students", len(students), width=130)
row.metric("Class average", f"{students['average'].mean():.0f}%", width=150)
row.metric("Need a look", len(helped), width=150, help="Below the pass mark in a subject, a clear fall, or no mark in the newest test")
weakest = by_subject["average"].idxmin()
row.metric("Lowest subject", weakest, width=260, help=f"Average {by_subject.loc[weakest, 'average']:.0f}%")

look, whole, one, compare = st.tabs(["Who needs a look", "Whole class", "One student", "Batches"])

with look:
    if helped.empty:
        st.success("Nobody is below the pass mark, nobody has fallen clearly, and no mark is missing.")
    else:
        st.write("Most subjects below the pass mark first. One weak test can be a bad day, so talk to the student before you decide.")
        many = 15
        rows = helped if st.session_state.get("all-rows") else helped.head(many)
        html = ""
        for _, s in rows.iterrows():
            known = s["average"] == s["average"]
            html += f"""<div class="help"><b>{esc(s['label'])}</b><span class="avg {'' if known and s['average'] < passing else 'ok'}">{f"{s['average']:.0f}%" if known else "–"}</span><span class="why">{esc('. '.join(s['reasons']))}</span></div>"""
        st.html(html)
        a, b = st.columns([1, 1])
        if len(helped) > many:
            a.toggle(f"Show all {len(helped)}", key="all-rows")
        listed = pd.DataFrame({"Student": helped["label"], "Number": helped["id"], "Batch": helped["batch"], "Average %": helped["average"].round(1), "Why": helped["reasons"].str.join(". ")})
        b.download_button("Download this list", safe_csv(listed), "needs-a-look.csv", "text/csv", icon=":material/download:")

with whole:
    st.subheader("Every student, every subject")
    st.caption("Each dot is one student in the newest test. The blue line and the number are the class average.")
    shift, figure = np.random.default_rng(1), go.Figure()
    for n, subject in enumerate(ml.subjects):
        part = now[now["subject"] == subject]
        low = part["pct"] < passing
        for rows, colour, name in ((part[~low], DOT, "Passed"), (part[low], RED, "Below the pass mark")):
            figure.add_scatter(x=rows["pct"], y=n + shift.uniform(-.24, .24, len(rows)), mode="markers", name=name, legendgroup=name, showlegend=n == 0,
                               marker=dict(color=colour, size=10, line=dict(color="#fff", width=1), symbol="circle" if colour == DOT else "diamond"),
                               customdata=np.stack([students.loc[rows["student"], "label"], [f"{m:g} / {o:g}" for m, o in zip(rows["mark"], rows["out_of"])]], axis=-1),
                               hovertemplate="<b>%{customdata[0]}</b><br>" + esc(subject) + ": %{customdata[1]}<extra></extra>")
        average = by_subject.loc[subject, "average"]
        figure.add_shape(type="line", x0=average, x1=average, y0=n - .36, y1=n + .36, line=dict(color=INK, width=3))
    figure.add_vline(x=passing, line=dict(color=RED, width=1, dash="dot"))
    show(figure, 130 + 78 * len(ml.subjects), xaxis=dict(range=[-2, 102], ticksuffix="%", gridcolor=GRID),
         yaxis=dict(tickvals=list(range(len(ml.subjects))), ticktext=[f"{esc(s)}<br><b>{by_subject.loc[s, 'average']:.0f}%</b>" for s in ml.subjects], range=[len(ml.subjects) - .4, -.6], showgrid=False))
    if ml.tests > 1:
        st.subheader("Class average, test by test")
        line = ml.marks.groupby(["subject", "test"])["pct"].mean().reset_index()
        figure = go.Figure()
        shades = [INK, "#c2570c", "#0f766e", "#7a3e9d", "#6b7280", "#a16207"]
        for n, subject in enumerate(ml.subjects):
            part = line[line["subject"] == subject]
            figure.add_scatter(x=part["test"], y=part["pct"], name=esc(subject), mode="lines+markers", line=dict(color=shades[n % 6], width=2.5, dash=["solid", "dot", "dash"][n // 6 % 3]), marker_size=8, hovertemplate="%{y:.0f}%")
        show(figure, 340, hovermode="x unified", xaxis=dict(tickvals=list(range(1, ml.tests + 1)), ticktext=[f"Test {t}" for t in range(1, ml.tests + 1)], showgrid=False, range=[.8, ml.tests + .2]), yaxis=dict(range=[0, 100], ticksuffix="%", gridcolor=GRID))
    st.subheader("Mark list")
    register = now.pivot(index="student", columns="subject", values="pct").reindex(index=students.index, columns=ml.subjects)
    register.insert(0, "Student", students["label"])
    register["Average"] = students["average"]
    numbers = [*ml.subjects, "Average"]
    st.dataframe(register.style.format("{:.0f}%", subset=numbers, na_rep="no mark").map(lambda v: f"color:{RED};font-weight:700" if v < passing else "", subset=numbers), hide_index=True, height=420, width="stretch", placeholder="no mark")

with one:
    who = st.selectbox("Student", students.index, format_func=lambda i: students.loc[i, "label"], key=f"who-{key}")
    s, mine = students.loc[who], now[now["student"] == who].set_index("subject")
    a, b, c = st.columns(3)
    a.metric("Average", f"{s['average']:.0f}%" if s["average"] == s["average"] else "–")
    b.metric("Since the first test", f"{s['change']:+.0f} points" if s["change"] == s["change"] else "–")
    c.metric("Subjects below the pass mark", len(s["below"]))
    if not mine.empty:
        order = [x for x in ml.subjects if x in mine.index]
        figure = go.Figure()
        figure.add_bar(x=mine.loc[order, "pct"], y=[esc(x) for x in order], orientation="h", name="This student", showlegend=False, marker_color=[RED if v < passing else INK for v in mine.loc[order, "pct"]], width=.5,
                       text=[f"{r.mark:g} / {r.out_of:g}" for r in mine.loc[order].itertuples()], textposition="auto", insidetextanchor="start", textfont_size=14, hovertemplate="%{y}: %{x:.0f}%<extra></extra>")
        for size, width, colour in ((34, 7, "#fff"), (30, 3, TEXT)):  # white edge, so the line also shows on a bar
            figure.add_scatter(x=by_subject.loc[order, "average"], y=[esc(x) for x in order], mode="markers", name="Class average", showlegend=colour == TEXT, marker=dict(symbol="line-ns", size=size, line=dict(width=width, color=colour)), hoverinfo="skip" if colour == "#fff" else None, hovertemplate=None if colour == "#fff" else "Class average: %{x:.0f}%<extra></extra>")
        show(figure, 110 + 54 * len(order), xaxis=dict(range=[0, 101], ticksuffix="%", gridcolor=GRID), yaxis=dict(autorange="reversed"))
    if ml.tests > 1:
        mine_all = ml.marks[(ml.marks["student"] == who)].pivot(index="subject", columns="test", values="mark").reindex(ml.subjects)
        mine_all = mine_all.rename(columns=lambda t: f"Test {t}").rename_axis("Subject")
        st.dataframe(mine_all.map(lambda v: "no mark" if v != v else f"{v:g}"), width="stretch")

    st.subheader("For the parents")
    a, b = st.columns(2, gap="large")
    with a:
        centre = st.text_input("Name of your school or centre", max_chars=80)
        note = st.text_area("Your note in the report", max_chars=600, placeholder="For example: please come to the meeting on Saturday at 10.")
        printable = [i for i in students.index if report.printable(students.loc[i, "label"]) and students.loc[i, "average"] == students.loc[i, "average"]]
        plain = all(report.printable(x) for x in [centre, note, *ml.subjects, *batches])
        if not plain:
            st.warning("The PDF can show English letters only. Write the centre, note and subjects in English letters.")
        else:
            if who in printable:
                st.download_button("Report for this student", lambda: report.make(ml, students, [who], centre, passing, note), "progress-report.pdf", "application/pdf", icon=":material/picture_as_pdf:", type="primary", on_click="ignore")
            else:
                st.info("No report for this student: there are no marks, or the name is not in English letters.")
            if printable:
                st.download_button(f"Reports for all {len(printable)}, one page each", lambda: report.make(ml, students, printable, centre, passing), "progress-reports.pdf", "application/pdf", icon=":material/picture_as_pdf:", on_click="ignore", help="Without the note, because the note is for one student")
    with b:
        language = st.segmented_control("Message", ["English", "മലയാളം"], default="English") or "English"
        said = [f"{x}: {mine.loc[x, 'mark']:g}/{mine.loc[x, 'out_of']:g}" for x in ml.subjects if x in mine.index]
        first = s["name"] or s["label"]
        if language == "English":
            message = f"Hello, these are the newest marks of {first}.\n" + "\n".join(said) + ("\nWe would like to talk with you about " + ", ".join(s["below"]) + ". When can we call?" if s["below"] else "")
        else:
            message = f"നമസ്കാരം, {first} എന്ന കുട്ടിയുടെ പുതിയ മാർക്ക്:\n" + "\n".join(said) + ("\n" + ", ".join(s["below"]) + ": ഇതിനെപ്പറ്റി സംസാരിക്കാൻ ആഗ്രഹിക്കുന്നു. എപ്പോൾ വിളിക്കാം?" if s["below"] else "")
        message = st.text_area("You can change it before you send it", message, height=190, key=f"message-{key}-{who}-{language}")
        number = insights.whatsapp_number(s["phone"])
        if number:
            st.link_button("Open in WhatsApp", f"https://wa.me/{number}?text={quote(message)}", icon=":material/chat:")
        else:
            st.caption("Add a column “Parent phone” with a 10-digit number to open the message in WhatsApp.")

with compare:
    if len(batches) < 2:
        st.info("Add a column “Batch” or “Class” to compare groups.")
    else:
        groups = insights.per_batch(ml, students, passing)
        st.write("Averages of the newest test. A small batch moves a lot with one or two students, so look at the number of students first.")
        shown = groups.rename(columns={"students": "Students", "average": "Average", "helped": "Below in a subject"}).rename_axis("Batch").reset_index()
        numbers = ["Average", *ml.subjects]
        st.dataframe(shown.style.format("{:.0f}%", subset=numbers, na_rep="no mark").map(lambda v: f"color:{RED};font-weight:700" if v < passing else "", subset=numbers), hide_index=True, width="stretch", placeholder="no mark")
