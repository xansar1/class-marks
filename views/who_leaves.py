import plotly.graph_objects as go
import streamlit as st

from dropout.estimate import REPORT as R
from dropout.estimate import chance
from look import DOT, GRID, INK, RED, TEXT, page, show

ORANGE = "#c2570c"
test, curves = R["test"], R["curves"]
none, few, half, full = R["bands"]
hundred = lambda v: f"{v * 100:.0f}"  # noqa: E731

page("Who leaves college, and how early can you see it?", f"The record of {R['students']:,} real students of one college in Portugal, without names. {hundred(R['left'])} of 100 left before the end.")

st.subheader("The first semester says most of it")
st.html(f"""<p class="answer">Of the students who passed <b>no subject</b> in the first semester, <b>{hundred(none['left'])} of 100</b> left.
Of those who passed <b>every subject</b>, <b>{hundred(full['left'])} of 100</b>.</p>""")
st.caption("Subjects passed in the first semester, and how many of 100 left")
names = [f"{n}<br>{b['students']:,} students" for n, b in zip(["No subject", "Fewer than half", "Half or more", "Every subject"], R["bands"])]
figure = go.Figure(go.Bar(y=names, x=[b["left"] * 100 for b in R["bands"]], orientation="h", width=.55, marker_color=[RED, RED, DOT, DOT],
                          text=[f"<b>{b['left'] * 100:.0f}</b> of 100" for b in R["bands"]], textposition=["inside", "inside", "outside", "outside"], insidetextanchor="start",
                          textfont=dict(size=15, color=["#fff", "#fff", TEXT, TEXT]), cliponaxis=False, hoverinfo="skip"))
show(figure, 290, xaxis=dict(range=[0, 101], gridcolor=GRID), yaxis=dict(autorange="reversed", ticksuffix="  "))

st.subheader("If you can talk to only some students")
st.write(f"A counsellor has no time for everyone. Here are three ways to decide whom to talk to first. The first needs only a sorted list. All were tried on {R['tested']:,} students the model had never seen.")
n = st.slider("Of 100 students, talk to", 5, 80, 30, step=5)
ways = {"rule": ("Fewest subjects passed first", ORANGE, "solid"), "model": ("Trained model after the first semester", INK, "solid"), "first_day": ("Trained model on the first day", DOT, "dash")}
for column, (key, (name, _, _)) in zip(st.columns(3), ways.items()):
    column.metric(name, f"{curves[key][n] * 100:.0f} of 100", help="Of 100 students who later left, this many are on the list")
st.caption(f"Of 100 students who later left, this many would be on your list. Picking by chance finds {n}.")
figure = go.Figure()
for key, (name, colour, dash) in ways.items():
    figure.add_scatter(x=list(range(101)), y=[v * 100 for v in curves[key]], name=name, mode="lines", line=dict(color=colour, width=3, dash=dash), hovertemplate="%{y:.0f}")
figure.add_scatter(x=[0, 100], y=[0, 100], name="By chance", mode="lines", line=dict(color="#6b7280", width=1.5, dash="dot"), hoverinfo="skip")
figure.add_vline(x=n, line=dict(color=TEXT, width=1))
show(figure, 420, hovermode="x unified", xaxis=dict(range=[0, 101], gridcolor=GRID, title="Students you talk to, of 100"), yaxis=dict(range=[0, 101], gridcolor=GRID, title="Found, of 100 who left"))
low, high = (v * 100 for v in test["gap30"])
st.info(f"With 30 talks, the model finds {curves['model'][30] * 100:.0f} and the simple rule {curves['rule'][30] * 100:.0f}. The true difference may lie anywhere from {abs(low):.0f} fewer to {high:.0f} more, so this test does not show that the model is better. A list sorted by subjects passed is a good start.", icon=":material/lightbulb:")

st.subheader("Try a student")
left, right = st.columns([3, 2], gap="large")
with left:
    course = st.selectbox("Course", R["courses"], index=R["courses"].index("Nursing"))
    a, b = st.columns(2)
    taken = a.number_input("Subjects taken", 1, 20, 6)
    passed = b.number_input("Subjects passed", 0, int(taken), min(4, int(taken)))
    grade = st.slider("Average grade of the passed subjects (0 to 20, pass is 10)", 10.0, 19.0, 12.5, .5, disabled=passed == 0)
    a, b = st.columns(2)
    age = a.number_input("Age when starting", 17, 60, 19)
    admission = b.number_input("Admission grade (95 to 190)", 95, 190, 126)
with right:
    p = chance({"course": course, "age": age, "admission": admission, "taken": taken, "share": passed / taken, "grade": grade if passed else None})
    st.metric("Of 100 students like this", f"{min(99, max(1, round(p * 100)))} left")
    st.progress(p)
    st.caption("This describes students of one college in Portugal. Do not use it to judge a student of yours, and never to refuse a place.")

st.subheader("How far to trust it")
a, b = st.columns(2, gap="large")
with a:
    st.markdown("**When the model says 24 of 100, is that right?**")
    c = R["calibration"]
    figure = go.Figure()
    figure.add_scatter(x=[0, 100], y=[0, 100], mode="lines", name="Exactly right", line=dict(color="#6b7280", width=1.5, dash="dot"), hoverinfo="skip")
    figure.add_scatter(x=[v["said"] * 100 for v in c], y=[v["left"] * 100 for v in c], mode="markers", name="Six groups of about 177 students", marker=dict(color=INK, size=13), hovertemplate="Said %{x:.0f}, left %{y:.0f}<extra></extra>")
    show(figure, 360, xaxis=dict(range=[0, 101], gridcolor=GRID, title="The model said, of 100"), yaxis=dict(range=[0, 101], gridcolor=GRID, title="Really left, of 100"))
with b:
    st.markdown("**Does it work equally well for everyone? No.**")
    st.dataframe([{"Group": g["group"], "Left, of 100": round(g["left"] * 100), "Found": round(g["found"] * 100), "Listed but stayed": round(g["wrong"] * 100)} for g in R["groups"]], hide_index=True, width="stretch")
    st.caption("From the learning part, each student scored by a model that had not seen that student")
    young, old = R["groups"][2], R["groups"][3]
    st.write(f"With 30 of 100 listed, it finds {hundred(old['found'])} of 100 leavers aged 25 or older, but only {hundred(young['found'])} of 100 younger ones. Older students who stay are also listed wrongly more often. A list like this must never be the only way to get help.")

with st.expander("How it was tested, and what was left out", icon=":material/science:"):
    e, small = R["extra"], R["choice"]["Logistic regression, 6 columns"]
    st.markdown(f"""
- **Test:** {R['learned']:,} students to learn and to choose the model, {R['tested']:,} for one final score. AUC {test['model']['auc']:.2f} for the model, {test['rule']['auc']:.2f} for the simple rule, {test['first_day']['auc']:.2f} on the first day.
- **Model:** logistic regression on course, age, admission grade, subjects taken, share passed and grade. Random forest and gradient boosting were not clearly better (AUC {R['choice']['Random forest, 11 columns']['auc']:.3f} and {R['choice']['Gradient boosting, 11 columns']['auc']:.3f} against {small['auc']:.3f} while learning).
- **Gender, nationality, parents, marital status, special needs:** left out. They add almost nothing (AUC {e['personal']['auc']:.3f} instead of {small['auc']:.3f}).
- **Fees paid, debt, scholarship:** left out, although they lift the AUC to {e['unsure']['auc']:.3f}. The data does not say when they were written down, and a student who has left also stops paying. That would be reading the answer.
- **Second semester:** left out, because by then many had already gone.
- **Already gone:** some students with no subject passed had probably left during the first semester. For them this comes too late.
- **No record:** {R['no_record']} students without any first-semester subject are not counted.
- **"Left"** means left by the end of the normal course time. Students still studying then count as not left.
""")
st.caption("Data: Realinho, Vieira Martins, Machado and Baptista (2021), Predict Students' Dropout and Academic Success, UCI Machine Learning Repository, doi.org/10.24432/C5MC89, CC BY 4.0.")
