# MedAssist

Healthcare platform with an AI-assisted symptom assessment. University
final year project, NED University of Engineering and Technology.

Not a medical service. No real patient data is used anywhere.

## Status

All seven phases are written. The machine-learning pipeline has been run
end to end on a small fake data set to prove the code works. The web
application has been run in a browser on one machine (doctor registration,
document upload, admin review, public listing); the 152 backend tests pass.
See "Known gaps".

## Main contribution: the symptom assessment

1. Red-flag check. Fixed Python rules, run before any model. A hit stops
   the assessment and sends the patient to urgent care.
2. Symptom extraction. Keyword matching, optionally helped by Gemini,
   which may only map words to codes that already exist.
3. Condition ranking. A classifier trained on DDXPlus.
4. Question selection. The next question is the one with the highest
   expected information gain: the one that most reduces uncertainty about
   the condition.
5. Explanation. Built from the symptoms that actually contributed.

The rule-based engine is the guaranteed fallback and never leaves the
project. If no trained model is present, the system uses it automatically.

## For a client: clean install, real doctors only

Double-click `setup-client.bat` instead of `setup-windows.bat`. It loads no
demo doctors and no demo patient. It asks you for the admin email and
password. Doctors then register themselves, upload their documents, and only
appear to patients once an administrator has verified their PMDC number and
activated them (Pending, Under review, Verified, Active; or Rejected).

- CNIC numbers and uploaded documents are encrypted with `DATA_ENCRYPTION_KEY`
  in `backend/.env`. **Back that key up.** Without it those records cannot be
  read, and it cannot be regenerated.
- Email and phone OTP checks are not built; they need an email or SMS provider.

## Quick start on Windows

Needs Python 3.11 or newer and Node 20 or newer. No Docker, no database
server: local development uses SQLite.

1. Extract the project to a folder without spaces, for example `C:\medassist`.
2. Double-click `setup-windows.bat`. It installs everything, creates the
   database, and loads demo data. Takes a few minutes.
3. Double-click `start-backend.bat`.
4. Double-click `start-frontend.bat`.
5. Open http://localhost:5173

Other scripts: `run-tests.bat` runs the backend tests, `reset-demo.bat`
wipes and reloads the demo data.

Demo accounts, password `demo1234` for all of them:

| Role | Email |
|---|---|
| Patient | patient@example.com |
| Doctor | sana.rehman@example.com |
| Admin | admin@example.com |

## Quick start on macOS or Linux

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python ../scripts/make_env.py
alembic upgrade head
python -m seeds.demo_all
uvicorn app.main:app --reload
```

Second terminal:

```bash
cd frontend && npm install && npm run dev
```

## Training the model

The API works without it, using the rule engine. To add the ML engine:

1. Download DDXPlus from https://figshare.com/articles/dataset/DDXPlus_Dataset/20043374
   (English version). Unzip into `ml/data/raw/`.
2. From the project root:

```bash
pip install -r ml/requirements.txt
python ml/src/explore.py          # checks the files match what the code expects
python ml/src/train.py            # 15 to 40 minutes on a laptop
python ml/src/simulate.py         # the information gain comparison and plot
cd backend
python -m seeds.import_ddxplus    # replaces the demo symptoms and conditions
```

3. In `backend/.env`, set `DIAGNOSIS_ENGINE=ml` and restart the backend.

Results land in `ml/reports/`. Details and caveats in `ml/README.md`.

## Technology

| Layer | Choice |
|---|---|
| Frontend | React 18, TypeScript, Vite 6, Tailwind CSS 4, React Router 6, TanStack Query 5 |
| Backend | Python 3.11+, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Database | SQLite for local work, PostgreSQL 16 supported |
| ML | pandas, NumPy, scikit-learn |
| Auth | JWT access and refresh tokens, bcrypt, role-based access |
| Video | Jitsi Meet |
| Optional LLM | Gemini Flash, extraction only |

## Project layout

```
backend/app/api/v1/endpoints   HTTP routes
backend/app/services           business rules
backend/app/diagnosis          the AI package: engines, red flags, extraction
backend/app/core               settings, security, information gain, model artifact
backend/app/models             database tables
backend/alembic/versions       four migrations
backend/seeds                  demo data and the DDXPlus importer
backend/tests                  122 tests
frontend/src                   React application
ml/src                         explore, train, simulate
docs/                          architecture, decisions, safety, demo script
```

## Known gaps, stated plainly

- Video calls, booking and the symptom assessment were not exercised in a
  browser. Run `run-tests.bat` and click through them before handing over.
- Changing the specialization needs an administrator. There is no admin
  screen for it yet.
- Email and phone OTP verification is not built.
- No trained model is included. It needs DDXPlus, which is 1.3 million rows
  and is not bundled. Every accuracy figure must come from your own run.
- DDXPlus severity is not yet mapped to urgency. Every imported condition is
  urgency 2 until the direction of the severity scale is checked.
- Free-text understanding on the DDXPlus vocabulary is limited without the
  LLM, because DDXPlus has no synonym lists. Complaint buttons cover the
  first turn.
- Embedded calls on the free `meet.jit.si` server end after 5 minutes.
  "Open in a new tab" avoids it. Self-hosting Jitsi is the real fix.
- Tokens are held in localStorage. An httpOnly cookie is the production
  choice and needs CSRF handling, which is not built.
- Notifications and health articles were cut to fit the schedule.

## Documentation

- `docs/ARCHITECTURE.md` design, schema, API
- `docs/DECISIONS.md` LLM choice, dataset comparison, phase order
- `docs/ai-safety.md` the rules, and where the code enforces each one
- `docs/demo-script.md` the click path for the examiner
- `ml/README.md` dataset provenance and evaluation method

## Attribution

DDXPlus: Fansi Tchango, A., Goel, R., Wen, Z., Martel, J., Ghosn, J. (2022).
DDXPlus: A New Dataset For Automatic Medical Diagnosis. NeurIPS Datasets and
Benchmarks Track. CC BY 4.0.

## Doctor onboarding and PMDC verification

**Flow.** A doctor registers at `/doctor/register` (4 steps: Personal, Professional, Practice, Submit)
and uploads documents. The account is created *unverified*, gets an ID like `MA-000012`, and every
admin is notified. Nobody is auto-approved. Patients can only see and book doctors whose status is
**Verified** (`active`).

**PMDC check is manual, by design.** PMDC publishes no public API and MedAssist does not scrape its
site. An admin looks the registration number up on https://www.pmdc.pk/ and records what it shows
(status, name, qualifications, validity, evidence). The result (passed / failed / inconclusive) is
computed on the server. A name mismatch, an invalid, suspended or expired registration, or any
missing confirmation can never lead to approval. An uploaded certificate alone is not proof.

**Statuses.** Submitted, Under review, Information required, Verified, Rejected, Suspended, Expired.
Rejection, suspension and information requests need a written reason. Every decision is written to
the audit log (admin, previous and new status, reason, time).

**Re-verification.** Changing legal name, PMDC number, qualifications, institution or specialty takes
a live doctor back to review. Changing fee, bio, clinic or availability does not. A failed recheck or
an expired PMDC validity date takes the doctor offline.

**Not built / needs outside services.** SMTP credentials (email), a Twilio account (phone OTP, untested
against a live account), online payments, WhatsApp, a persisted "Draft" status (the wizard keeps its
draft in the browser session), httpOnly-cookie sessions.

**Database.** `cd backend && alembic upgrade head` applies migration `0007_doctor_onboarding`.

**New endpoints** (existing routes were extended rather than duplicated):
`POST /auth/email/send-verification`, `/auth/email/verify`, `/auth/password/forgot`, `/auth/password/reset`,
`GET /auth/phone/status`, `POST /auth/phone/send-otp`, `/auth/phone/verify-otp`,
`GET/PUT/PATCH /doctors/me`, `GET /doctors/me/verification-status`, `GET /doctors/{id}/reviews`,
`POST /appointments/{id}/review`, `GET /notifications`, `POST /notifications/read-all`, `POST /notifications/{id}/read`,
`POST /admin/doctors/{id}/pmdc-check|start-review|approve|reject|request-info|suspend`.

## AI assistant (conversational)

Set `LLM_API_KEY` (a Groq key by default, see `.env.example`) and `/ai-diagnosis` becomes a free-form chat in
English, Urdu or Roman Urdu, also reachable from a chat button on every page. The model can call three tools backed by the database: `find_doctors`,
`doctor_availability` (real free slots) and `doctor_details`, so every doctor, fee and time it states
comes from MedAssist, never from the model's memory. Emergency phrases (chest pain, breathlessness, stroke
signs, heavy bleeding, self-harm) are caught by plain code before the model is called. The model is a
general pre-trained LLM, not trained on this project; it gives general information, not a diagnosis.
Endpoints: `GET /assistant/status`, `POST /assistant/chat` (open to visitors, 12 requests/minute per address).
Without a key the original guided questionnaire is used.
