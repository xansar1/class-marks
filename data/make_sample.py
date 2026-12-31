"""Makes data/sample.csv: 48 students who do not exist. Run: python data/make_sample.py"""
from pathlib import Path

import numpy as np
import pandas as pd

r = np.random.default_rng(7)
first = "Aadhya Abin Adil Aiswarya Ajmal Akhil Alan Aleena Amal Ameena Anagha Anjana Arjun Athira Basil Bilal Diya Fahad Farhan Fathima Gayathri Gokul Hanna Hari Irfan Jithin Jisna Keerthana Liya Megha Midhun Minha Naveen Nihal Nandana Parvathy Rahul Reshma Rohith Safa Sanjay Shifa Sneha Sreehari Theertha Vishnu Yadhu Zayan".split()
n = len(first)
able, going = r.normal(62, 13, n), r.normal(2, 6, n)
table = pd.DataFrame({"Admission No": [f"D{i:03d}" for i in range(1, n + 1)], "Student Name": [f"{f} {c}" for f, c in zip(first, r.choice(list("ABCDEFGHJKLMNPRSTV"), n))], "Batch": r.choice(["Morning", "Evening", "Weekend"], n)})
for subject, level in (("Physics", -7), ("Chemistry", 0), ("Biology", 6), ("Maths", -3)):
    liking = r.normal(0, 8, n)
    for test in (1, 2, 3):
        mark = np.clip(able + level + liking + going * (test - 2) + r.normal(0, 6, n), 3, 99).round().astype(int).astype(object)
        mark[r.random(n) < 0.02] = "AB"
        table[f"{subject} {test}"] = mark
table.to_csv(Path(__file__).with_name("sample.csv"), index=False)
