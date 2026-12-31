"""Makes dropout/report.json, which the page shows. Run: python -m dropout.train

Question: after the first semester, which students will have left by the end of the normal course time?

Left out on purpose
- everything of the 2nd semester: by then many have already gone
- fees paid, debt, scholarship: the data does not say when they were written down. A student who left also stops paying,
  so these columns can give the answer away
- gender, nationality, parents, marital status, special needs: `extra` shows that they add nothing
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DATA = Path(__file__).resolve().parents[1] / "data" / "dropout-portalegre.csv.gz"
OUT = Path(__file__).with_name("report.json")
COURSES = {33: "Biofuel Production", 171: "Animation and Multimedia Design", 8014: "Social Service (evening)", 9003: "Agronomy", 9070: "Communication Design", 9085: "Veterinary Nursing", 9119: "Informatics Engineering", 9130: "Equine Studies", 9147: "Management", 9238: "Social Service", 9254: "Tourism", 9500: "Nursing", 9556: "Oral Hygiene", 9670: "Advertising and Marketing", 9773: "Journalism and Communication", 9853: "Basic Education", 9991: "Management (evening)"}
FIRST_DAY = ["course", "age", "admission", "previous", "order"]
SMALL = ["course", "age", "admission", "taken", "share", "grade"]
FULL = [*SMALL, "previous", "order", "tries", "no_exam", "credited"]
PERSONAL = ["Gender", "Nacionality", "Marital status", "Displaced", "Educational special needs", "International", "Mother's qualification", "Father's qualification", "Mother's occupation", "Father's occupation"]
UNSURE = ["Tuition fees up to date", "Debtor", "Scholarship holder"]
CODES = {"course", "Nacionality", "Marital status", "Mother's qualification", "Father's qualification", "Mother's occupation", "Father's occupation"}


def load() -> tuple[pd.DataFrame, pd.Series, int]:
    raw = pd.read_csv(DATA, sep=";")
    raw.columns = raw.columns.str.strip()
    no_record = raw["Curricular units 1st sem (enrolled)"] == 0
    raw = raw[~no_record].reset_index(drop=True)
    first = lambda what: raw[f"Curricular units 1st sem ({what})"]  # noqa: E731
    x = pd.DataFrame({"course": raw["Course"].map(COURSES), "age": raw["Age at enrollment"], "admission": raw["Admission grade"], "previous": raw["Previous qualification (grade)"], "order": raw["Application order"],
                      "taken": first("enrolled"), "share": first("approved") / first("enrolled"),
                      "grade": first("grade").where(first("approved") > 0),  # 0 means nothing was passed, not a grade of 0
                      "tries": first("evaluations"), "no_exam": first("without evaluations"), "credited": first("credited")})
    return pd.concat([x, raw[PERSONAL + UNSURE]], axis=1), (raw["Target"] == "Dropout").astype(int), int(no_record.sum())


def pipe(columns: list[str], model=None):
    codes = [c for c in columns if c in CODES]
    return make_pipeline(make_column_transformer((OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=20, sparse_output=False), codes),
                                                 (make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), [c for c in columns if c not in codes])),
                         LogisticRegression(C=0.3, max_iter=5000) if model is None else model)


def rule(x: pd.DataFrame) -> pd.Series:
    """No model: fewest subjects passed first, then the lowest grade."""
    return (1 - x["share"]) * 100 + (20 - x["grade"].fillna(0)) / 100


def curve(y: pd.Series, score) -> list[float]:
    """Of all who left, the share that is on a list of the top 0%, 1% ... 100%. Equal scores share their place."""
    t = pd.DataFrame({"y": np.asarray(y), "s": np.asarray(score)}).groupby("s")["y"].agg(["size", "sum"]).sort_index(ascending=False)
    listed, found = np.r_[0, t["size"].cumsum()], np.r_[0, t["sum"].cumsum()]
    return [round(float(v), 4) for v in np.interp(np.linspace(0, 1, 101) * listed[-1], listed, found) / found[-1]]


def scores(y: pd.Series, score, brier: bool = True) -> dict:
    out = {"auc": round(float(roc_auc_score(y, score)), 3), "found30": curve(y, score)[30]}
    return out | ({"brier": round(float(brier_score_loss(y, score)), 3)} if brier else {})


def main() -> None:
    x, y, no_record = load()
    learn, final = train_test_split(x.index, test_size=0.25, stratify=y, random_state=0)
    folds = StratifiedKFold(5, shuffle=True, random_state=0)
    guess = lambda columns, model=None: cross_val_predict(pipe(columns, model), x.loc[learn, columns], y[learn], cv=folds, method="predict_proba")[:, 1]  # noqa: E731
    small = guess(SMALL)
    choice = {"Logistic regression, 6 columns": scores(y[learn], small), "Logistic regression, 11 columns": scores(y[learn], guess(FULL)),
              "Random forest, 11 columns": scores(y[learn], guess(FULL, RandomForestClassifier(500, min_samples_leaf=5, n_jobs=-1, random_state=0))),
              "Gradient boosting, 11 columns": scores(y[learn], guess(FULL, HistGradientBoostingClassifier(learning_rate=0.05, max_iter=150, max_leaf_nodes=12, l2_regularization=5, random_state=0)))}
    extra = {"personal": scores(y[learn], guess(SMALL + PERSONAL)), "unsure": scores(y[learn], guess(SMALL + UNSURE))}

    # Everything above was decided on the learning part. The final part is looked at once, here.
    model, start = pipe(SMALL).fit(x.loc[learn, SMALL], y[learn]), pipe(FIRST_DAY).fit(x.loc[learn, FIRST_DAY], y[learn])
    p, p0, r, truth = model.predict_proba(x.loc[final, SMALL])[:, 1], start.predict_proba(x.loc[final, FIRST_DAY])[:, 1], rule(x.loc[final]), y[final]
    random = np.random.default_rng(0)
    gap = []
    for _ in range(2000):
        i = random.integers(0, len(truth), len(truth))
        gap.append(curve(truth.iloc[i], p[i])[30] - curve(truth.iloc[i], r.iloc[i])[30])

    share = x["share"]
    band = np.select([share == 0, share < 0.5, share < 1], ["None", "Fewer than half", "Half or more"], "All")
    bands = [{"passed": b, "students": int((band == b).sum()), "left": round(float(y[band == b].mean()), 3)} for b in ("None", "Fewer than half", "Half or more", "All")]

    groups, listed = [], small >= np.quantile(small, 0.7)
    part, left = x.loc[learn], y[learn].to_numpy() == 1
    for name, who in {"Women": part["Gender"] == 0, "Men": part["Gender"] == 1, "Under 25": part["age"] < 25, "25 and older": part["age"] >= 25}.items():
        w = who.to_numpy()
        groups.append({"group": name, "students": int(w.sum()), "left": round(float(left[w].mean()), 3), "found": round(float(listed[w & left].mean()), 3), "wrong": round(float(listed[w & ~left].mean()), 3)})
    order = np.argsort(p)
    calibration = [{"said": round(float(p[i].mean()), 3), "left": round(float(truth.iloc[i].mean()), 3), "students": len(i)} for i in np.array_split(order, 6)]

    final_model = pipe(SMALL).fit(x[SMALL], y)
    table, log = final_model[0], final_model[1]
    numbers = [c for c in SMALL if c != "course"]
    fill, scale = table.named_transformers_["pipeline"]
    k = len(log.coef_[0]) - len(scale.mean_)
    names = table.named_transformers_["onehotencoder"].get_feature_names_out(["course"])
    weights = {"start": float(log.intercept_[0]), "courses": {n.removeprefix("course_"): float(w) for n, w in zip(names, log.coef_[0][:k])},
               "numbers": [{"name": n, "fill": float(f), "mean": float(m), "sd": float(s), "weight": float(w)} for n, f, m, s, w in zip(numbers, fill.statistics_, scale.mean_, scale.scale_, log.coef_[0][k:])],
               "no_grade": {"mean": float(scale.mean_[-1]), "sd": float(scale.scale_[-1]), "weight": float(log.coef_[0][-1])}}
    check = [{"student": json.loads(x.loc[i, SMALL].to_json()), "p": float(final_model.predict_proba(x.loc[[i], SMALL])[0, 1])} for i in final[:20]]

    OUT.write_text(json.dumps({
        "students": len(x), "no_record": no_record, "left": round(float(y.mean()), 4), "learned": len(learn), "tested": len(final), "left_in_test": int(truth.sum()),
        "bands": bands, "choice": choice, "extra": extra,
        "test": {"model": scores(truth, p), "rule": scores(truth, r, False), "first_day": scores(truth, p0), "gap30": [round(float(np.quantile(gap, q)), 3) for q in (0.025, 0.975)]},
        "curves": {"model": curve(truth, p), "rule": curve(truth, r), "first_day": curve(truth, p0)},
        "groups": groups, "calibration": calibration, "courses": sorted(x["course"].unique()), "weights": weights, "check": check}, indent=1))
    print(json.dumps({k: v for k, v in json.loads(OUT.read_text()).items() if k not in ("curves", "weights", "check", "courses")}, indent=1))


if __name__ == "__main__":
    main()
