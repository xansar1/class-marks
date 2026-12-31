# Class marks

**[Open the live app](https://class-marks.streamlit.app)**

Two pages: a tool for teachers, and a study of who leaves college.

Built with Python, Streamlit and scikit-learn, with help from AI.

## Class marks

For teachers and coaching centres. Put in a mark list and see who needs help, in which subject, and make a report for every parent.

![Every student in every subject, with those below the pass mark in red](docs/class.png)

## Who leaves college?

What 4,244 real students of one college in Portugal show, tested on 1,061 students the model never saw:

| With 30 talks for every 100 students, after the first semester | Leavers found, of 100 |
| --- | --- |
| Trained model | 71 |
| Simple rule: fewest subjects passed first | 69 |
| Trained model on the first day | 51 |
| By chance | 30 |

The test does not show that the model beats the simple rule. The page says so, and also shows for whom it works less well. Personal data such as gender or nationality is not used. Fee and scholarship columns are left out because they can give the answer away.

![Leavers found for each number of talks](docs/dropout.png)

## Start

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

It opens with an example of 48 students who do not exist.

## The mark list

A `.csv` or `.xlsx` file with one row per student and one column per subject. For several tests write the number after the subject:

| Name | Batch | Parent phone | Physics 1 | Physics 2 | Maths 1 | Maths 2 |
| --- | --- | --- | --- | --- | --- | --- |

Name, number, batch, phone and marks are found by their headings, and can be corrected on the page. Columns such as Total or Rank are left out.

## What it shows

- **Who needs a look:** below the pass mark, a clear fall since the first test, or no mark
- **Whole class:** every student in every subject, and the class average test by test
- **One student:** marks next to the class average, a PDF report, and a message for WhatsApp in English or Malayalam
- **Batches:** averages with the number of students

## How it decides

By rules a teacher can check by hand. Nothing is predicted for your students. An absent student or an unreadable mark stays empty and is never counted as 0. "Average" uses the newest test each student wrote.

## Real students

The list is read into memory and not saved by this app. On a public website it still travels to that server, so ask your school or centre first, or run it on your own computer. The repository must never hold real students or passwords; a test checks this.

## Limits

- PDF reports show English letters only.
- There are no logins. Anyone who can open the page can use it, but nobody sees another person's list.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

To train the model again: `pip install scikit-learn`, then `python -m dropout.train`.

| File | What it does |
| --- | --- |
| `app.py`, `views/`, `look.py` | The two pages and their style |
| `marks/read.py` | Reads the list |
| `marks/insights.py` | Averages and who needs a look |
| `marks/report.py` | PDF reports |
| `dropout/train.py` | Trains and tests the dropout model, writes `report.json` |
| `dropout/estimate.py` | Uses the trained numbers on the page |

## Data

Realinho, V., Vieira Martins, M., Machado, J. and Baptista, L. (2021). *Predict Students' Dropout and Academic Success*. UCI Machine Learning Repository. https://doi.org/10.24432/C5MC89, CC BY 4.0. Only compressed, not changed.
