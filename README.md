# MUFSAL

MUFSAL is a web application that grades knee osteoarthritis from a single X-ray on the Kellgren–Lawrence scale (KL 0–4), that is be uploaded from the patient or the radiologist, and puts the result in front of an orthopedic doctor to approve it before the patient ever sees it.

A patient or a radiologist uploads one knee X-ray and answers a short questionnaire. A deep learning model returns a KL grade and a confidence score. The case is placed in a doctor's queue, most urgent first. The doctor reads the X-ray with the model's output beside it, settles the final grade and writes theier own notes on the case (the system will not accept a report without them!) then approve it. Only then does the patient receive a result: the doctor's notes and the grade, in plain language, in Arabic or English.

**The model never has the last word.** Nothing reaches a patient without a licensed doctor approving it.

---

## Repository layout

```
2026-GP1-02/
├── README.md               this file
├── AUTHORS.md              the team
├── models/                 the deep learning notebooks
│   └── 3-classes/          the three-class experiments
├── pre-processing/         image preparation before training
└── web/                    the MUFSAL web application
    ├── assets/             site images
    ├── static/             CSS and JavaScript
    └── backend/
        ├── main.py             the FastAPI application
        ├── schema.sql          the database: tables, keys and constraints
        ├── seed.sql            demonstration data
        ├── routes_*.py         one module per group of pages
        ├── queries_*.py        every SQL statement the app runs
        ├── texts_*.py          the Arabic and English page text
        ├── templates/          the Jinja pages
        └── tests/
```

---

## Technologies

**Web application** — Python with FastAPI, Jinja2 templates, PostgreSQL through psycopg 3, bcrypt for passwords, itsdangerous for signed sessions, uvicorn as the server. The front end is plain HTML, CSS and JavaScript, with no framework.

**Model** — PyTorch and torchvision, with timm for the architectures. DenseNet201, EfficientNetB5, Xception and KL-FuseNet were trained and compared. Supporting work used scikit-learn, OpenCV, Pillow, NumPy, pandas, matplotlib and seaborn, in Jupyter notebooks. The chosen model (KL-FuseNet) is served as an HTTP API from a Hugging Face Space, so the web application holds no model weights.

**Data** — public Kaggle knee osteoarthritis datasets
(`shashwatwork/knee-osteoarthritis-dataset-with-severity` and `akash10rout/koa-dataset`).

---

## launch instructions

You need **Python 3.11 or newer** and **PostgreSQL**.

**1. Install the dependencies**

```
cd web/backend
python -m venv venv
venv\Scripts\activate        # on macOS or Linux: source venv/bin/activate
pip install -r requirements.txt
```

**2. Create the database**

Make an empty database called `mufsal`, then run the two SQL files against it, in order:

```
psql -d mufsal -f schema.sql
psql -d mufsal -f seed.sql
```

(In pgAdmin: open a Query Tool on `mufsal` and run `schema.sql`, then `seed.sql`.)

**3. Write the settings file**

Copy `env.example` to `.env` in the same folder and fill it in:

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=mufsal
DB_USER=postgres
DB_PASSWORD=your_postgres_password
SESSION_SECRET=any_long_random_string
MODEL_API_URL=https://<the-space>.hf.space
MODEL_API_KEY=the_key_saved_in_the_space
```

**4. Start the server**

```
uvicorn main:app --reload
```

Then open `http://127.0.0.1:8000`.

---

## Trying it

Every demonstration account uses the password `Mufsal@123`.

| Role | Email |
|---|---|
| Patient | sarah@mufsal.test |
| Orthopedic doctor | khalid@mufsal.test |
| Radiologist | huda@mufsal.test |
| Administrator | admin@mufsal.test |

A full walk-through: sign in as the patient, upload a knee X-ray and answer the questionnaire; sign in as the doctor to see the case waiting with the model's grade beside it, set the final grade and sign it; sign back in as the patient to read the report.

`web/backend/README-database.md` documents the database in more detail, and
`web/backend/tests/` holds the tests.
