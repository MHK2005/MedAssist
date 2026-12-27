# MedAssist FYP: architecture and implementation plan

Status: planning only. No code written yet.
Prepared: 13 September 2026

---

## 0. What I inspected

I checked the working directory available to me in this session:

| Path | Contents |
|---|---|
| `/mnt/user-data/uploads/` | empty |
| `/home/claude/` | empty apart from npm and cache config |
| `/mnt/user-data/outputs/` | empty (this file) |

So the plan below assumes a greenfield project.

One thing to be clear about before anything else. This chat session runs in a sandbox that starts empty and is wiped between tasks, and it has no network access. It is not sitting inside your repository. If you already have code on your laptop or on GitHub under `ZainDev04`, I cannot see it from here, and I cannot run `git clone` to fetch it. Your development rule 1 says inspect existing files before creating or modifying anything, which is the right rule, and I can only follow it if the files are in front of me. Two ways to do that:

1. Upload the files or a zip of the repo into the chat. Then I can read them properly.
2. Use Claude Code instead for the build phases. It runs in your actual repo, reads and edits real files, and runs your tests. For a project of this size that is the better home for phases 1 onwards. Keep this chat for design arguments and report writing.

---

## 1. Scope: what I would cut before writing a line

The brief lists about 40 distinct pages across four areas, plus WebRTC, plus an ML model, plus a conversational assessment engine. Counted honestly that is two or three separate final year projects. The failure mode is predictable: the CRUD work expands, the AI feature gets built in the last three weeks, and the graded contribution is the weakest part of the submission.

Recommended cuts, all reversible if time allows:

- Admin area shrinks to one page: a statistics dashboard plus a table for verifying doctor accounts. Managing patients, appointments and the diagnosis system through an admin UI adds a lot of screens and demonstrates nothing new. Database access covers those cases.
- Health Information section becomes 5 to 8 static articles in the repo as markdown. Not a CMS.
- Medical records becomes file upload and download with metadata. No viewer, no DICOM, no OCR.
- Notifications become an in-app list. No email, no SMS.
- Consultation history and patient information in the doctor area are views over the appointments and consultations tables, not separate subsystems.

What stays at full weight is the diagnosis system, because that is what the project is assessed on.

---

## 2. The honest problem with the AI component

This is the part I want you to read carefully, because it affects what you can claim in the report and what an examiner can challenge you on.

The brief asks for two different things and treats them as one:

1. A conversational agent that collects symptoms through natural dialogue.
2. An ML model trained on a symptom and disease dataset.

Left to itself, that combination produces a common FYP outcome: the language model does all the real work, the classifier is decoration, and the report claims a model accuracy figure that means nothing.

Two specific traps.

**The dataset trap.** The widely used public symptom and disease datasets, including the Kaggle set with 41 diseases and 132 binary symptom columns, are generated from a symptom-to-disease lookup table rather than collected from patients. Every row for a given disease is drawn from the same fixed symptom set. A decision tree reaches near 100 percent test accuracy on it. That number measures the generator, not diagnostic skill. If you put "99.6% accuracy" in your report without saying this, and your examiner knows the dataset, the viva goes badly. If you say it yourself first, you look like someone who understands their data.

**The decoration trap.** If a language model writes the questions and also writes the final assessment, the classifier can be deleted and nothing changes. Your own development rule 13 covers this: do not fake AI predictions and present them as real medical intelligence.

The fix is to make the classifier load-bearing in a way that cannot be faked, by giving it a job the language model is not doing.

### The design that avoids both traps

Split the engine into three stages with separate responsibilities:

**Stage 1, understanding.** Turn free text into symptom codes. Input is "I have fever, cough and sore throat", output is a set of IDs from the `symptoms` table plus duration and severity where stated. Two interchangeable implementations: a fuzzy match against a synonym list, and an LLM call constrained to return only codes that exist in the table. Anything not in the table is dropped, never invented.

**Stage 2, question selection.** This is the part worth defending in a viva. After each answer, the classifier produces a probability distribution over conditions. The next question is chosen as the symptom whose answer would reduce the entropy of that distribution the most, given the symptoms already known. In other words, expected information gain. The classifier now decides the conversation, so removing it breaks the system. You can also show a plot of entropy falling per turn, which is a much better figure for a report than a fake accuracy number.

**Stage 3, ranking and explanation.** The classifier gives the top 3 conditions with scores. Explanations are generated from a template using the symptoms that actually contributed, so every sentence traces back to data. An LLM may rewrite that text for readability, but it is passed the condition list as fixed input and is never allowed to add, remove or reorder conditions.

**Red flags sit outside all three.** Chest pain, difficulty breathing, one sided weakness, confusion, severe bleeding, and similar warning signs are checked by deterministic Python code against a list stored in the database, before any model output is shown. Emergency detection never depends on a model behaving well. This is both safer and easier to defend than "we asked the LLM to notice emergencies".

### What you can then claim

Measured on a held out split, with the dataset provenance stated. Reported as top-1 and top-3 retrieval of the labelled condition, not as accuracy of diagnosis. Language throughout stays at "possible condition", "preliminary assessment", "based on the information provided". The system is decision support for a patient deciding whether to see a doctor, and that is a legitimate and defensible framing.

### Safety boundaries for the build

Keep the diagnosis feature behind login. Use test accounts and seeded data only. Never deploy it publicly during development. Put the disclaimer in the API response body, not only in the UI, so it cannot be lost if the result is rendered somewhere else. Store the disclaimer version alongside each result.

---

## 3. Stack

Your proposed stack is sound and I am keeping almost all of it.

| Layer | Choice | Note |
|---|---|---|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS | TypeScript because the compiler is the only reviewer this project has |
| Routing | React Router v6 | |
| Server state | TanStack Query | Removes most hand written loading and error state |
| Backend | Python 3.11, FastAPI, Pydantic v2 | |
| ORM | SQLAlchemy 2.0 with Alembic | Migrations keep schema changes reversible |
| Database | PostgreSQL 16 | JSONB is useful for transcripts and red flag lists |
| ML | pandas, NumPy, scikit-learn | XGBoost only if a measured comparison justifies it |
| Auth | JWT, access plus refresh, bcrypt via passlib | |
| Video | Jitsi Meet external API in an iframe | Argued below |
| Dev environment | Docker Compose for Postgres | One command to a clean database, and easy to reset |

### Two deviations I want to argue for

**Video: Jitsi, not raw WebRTC.** Raw WebRTC means writing a signalling server, handling ICE, and running a TURN relay. TURN is the part that gets skipped and then the demo fails, because symmetric NAT on a university network blocks direct peer connections and roughly 15 to 20 percent of real calls need a relay. Debugging that in the demo room is not a position you want to be in. Jitsi needs a room name and an iframe. Your backend generates an unguessable room name per appointment, returns it only to the two participants, and the call works. The FYP contribution is the diagnosis engine, not video plumbing.

The caveat to state in your report: the public `meet.jit.si` instance means media passes through a third party server, which is not acceptable for real patient data. Mitigations you should implement anyway, because they are cheap and they show you thought about it: room names are random 32 character strings, they are issued only within a time window around the appointment, and they are never guessable from the appointment ID. Self hosting Jitsi is the production answer and you can say so without doing it.

**The diagnosis service is a Python package inside the FastAPI app, not a separate microservice.** Your diagram in section 5 shows Frontend to Backend API to Diagnosis Service to Model. That separation is correct as a code boundary and wrong as a deployment boundary for this project. Keep it as `backend/app/diagnosis/` behind a Protocol interface. One process, one deployment, no inter service HTTP to debug. If you later need to scale it or run it on a GPU box, the interface is already there and moving it out is a day of work.

---

## 4. System architecture

```
Browser (React SPA)
  |
  |  HTTPS, JSON, JWT in Authorization header
  v
FastAPI application
  |
  +-- routers/          request handling, auth guards, response shaping
  +-- services/         business rules (appointments, users, records)
  +-- diagnosis/        the AI package, described below
  +-- models/           SQLAlchemy ORM
  |
  v
PostgreSQL
```

Video media does not pass through the backend. The browser talks to Jitsi directly; the backend only issues the room name.

Inside the diagnosis package:

```
DiagnosisEngine (Protocol)
  |
  +-- extract(text, state)      -> symptom codes, duration, severity
  +-- next_question(state)      -> question chosen by information gain
  +-- check_red_flags(state)    -> deterministic, runs first, can halt the flow
  +-- assess(state)             -> ranked conditions with matched symptoms
```

Two implementations behind that Protocol:

- `RuleEngine`, no external calls, keyword and synonym matching, fixed question order. Works offline, works with no API key, and is the fallback when the LLM call fails or times out.
- `LlmEngine`, uses a language model for extraction and for rewriting explanation text only. Question selection and ranking still come from the classifier in both implementations.

The router never knows which engine is active. A single environment variable switches them. This means the chat UI can be built and tested in week one against the rule engine, before any model exists.

---

## 5. Folder structure

```
medassist/
├── docker-compose.yml
├── README.md
├── .env.example
├── docs/
│   ├── ARCHITECTURE.md
│   ├── api.md
│   ├── database.md
│   └── demo-script.md
│
├── backend/
│   ├── pyproject.toml
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py                 reads env vars, no defaults for secrets
│   │   ├── database.py
│   │   ├── dependencies.py           get_current_user, require_role
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── doctor.py
│   │   │   ├── appointment.py
│   │   │   ├── diagnosis.py
│   │   │   └── record.py
│   │   ├── schemas/                  Pydantic request and response models
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── doctors.py
│   │   │   ├── appointments.py
│   │   │   ├── diagnosis.py
│   │   │   ├── records.py
│   │   │   ├── consultations.py
│   │   │   └── admin.py
│   │   ├── services/
│   │   │   ├── auth_service.py
│   │   │   ├── availability_service.py
│   │   │   ├── booking_service.py
│   │   │   └── video_service.py
│   │   ├── diagnosis/
│   │   │   ├── interface.py          the Protocol and the state dataclass
│   │   │   ├── rule_engine.py
│   │   │   ├── llm_engine.py
│   │   │   ├── classifier.py         loads the trained model, predict_proba
│   │   │   ├── question_policy.py    information gain selection
│   │   │   ├── red_flags.py
│   │   │   ├── explain.py            template based rationale
│   │   │   └── artifacts/            model.pkl, encoders, version.json
│   │   └── core/
│   │       ├── security.py           hashing, JWT encode and decode
│   │       └── errors.py
│   ├── seeds/
│   │   ├── specializations.py
│   │   ├── symptoms.py
│   │   ├── conditions.py
│   │   └── demo_users.py
│   └── tests/
│       ├── test_auth.py
│       ├── test_booking.py
│       └── test_diagnosis.py
│
├── ml/
│   ├── notebooks/
│   │   ├── 01-data-exploration.ipynb
│   │   ├── 02-baseline-models.ipynb
│   │   └── 03-information-gain.ipynb
│   ├── data/
│   │   ├── raw/                      gitignored
│   │   └── processed/
│   ├── src/
│   │   ├── load.py
│   │   ├── features.py
│   │   ├── train.py
│   │   └── evaluate.py
│   └── README.md                     dataset source, licence, known limits
│
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tailwind.config.js
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── api/
        │   ├── client.ts             axios instance, token refresh
        │   └── endpoints/
        ├── types/                    mirrors backend schemas
        ├── context/AuthContext.tsx
        ├── components/
        │   ├── ui/                   Button, Card, Input, Modal, Badge
        │   ├── layout/               PublicNav, DashboardShell, Sidebar
        │   ├── doctors/              DoctorCard, FilterPanel
        │   ├── appointments/         SlotPicker, AppointmentCard
        │   └── diagnosis/            ChatWindow, MessageBubble, TypingDots,
        │                             SuggestionChips, ResultPanel, RedFlagAlert
        ├── pages/
        │   ├── public/               Home, About, FindDoctors, DoctorDetail,
        │   │                         HealthInfo, Login, Register
        │   ├── patient/              Dashboard, Profile, Diagnosis, History,
        │   │                         Appointments, Records, VideoRoom
        │   ├── doctor/               Dashboard, Profile, Requests, Schedule,
        │   │                         PatientView, VideoRoom
        │   └── admin/                Dashboard
        └── routes/ProtectedRoute.tsx
```

---

## 6. Database schema

Fourteen tables. Every foreign key is indexed. `users` holds authentication only; role specific data lives in `patients` and `doctors`, both keyed on `user_id`.

### Identity

**users**: `id` PK, `email` unique not null, `password_hash`, `role` enum (patient, doctor, admin), `full_name`, `phone`, `is_active` default true, `created_at`. Index on `email`.

**patients**: `user_id` PK and FK to users on delete cascade, `date_of_birth`, `gender`, `city`.

**doctors**: `user_id` PK and FK to users, `specialization_id` FK, `registration_no` unique, `bio` text, `experience_years` int, `consultation_fee` numeric, `city`, `is_verified` bool default false. Index on `(specialization_id, city, is_verified)` for search.

**specializations**: `id` PK, `name` unique, `slug`, `description`.

Store the minimum. No national ID numbers, no full addresses, no insurance details. Section 12 of your brief asks you to avoid storing unnecessary sensitive patient information, and the easiest way to comply is to never add the column.

### Scheduling

**doctor_availability**: `id` PK, `doctor_id` FK, `weekday` smallint 0 to 6, `start_time`, `end_time`, `slot_minutes` default 30, `consult_type` enum (in_person, online, both). Check constraint `start_time < end_time`. Index on `(doctor_id, weekday)`.

**appointments**: `id` PK, `patient_id` FK, `doctor_id` FK, `scheduled_start` timestamptz, `scheduled_end`, `consult_type`, `status` enum (pending, confirmed, cancelled, completed, no_show), `reason` text, `diagnosis_session_id` FK nullable, `video_room_name` varchar nullable, `created_at`. Unique constraint on `(doctor_id, scheduled_start)` so the database prevents double booking even if two requests race. Index on `(patient_id, status)` and `(doctor_id, scheduled_start)`.

That nullable `diagnosis_session_id` is what connects the AI feature to the booking flow. When a patient clicks Consult a Doctor from an assessment, the session ID travels with them, the doctor sees the transcript, and your demo has a story instead of a set of disconnected screens.

**consultations**: `id` PK, `appointment_id` FK unique, `started_at`, `ended_at`, `doctor_notes` text, `follow_up_date` date nullable.

### Diagnosis

**symptoms**: `id` PK, `code` unique, `name`, `synonyms` jsonb, `body_system`, `is_red_flag` bool default false.

**conditions**: `id` PK, `code` unique, `name`, `description`, `specialization_id` FK nullable, `general_advice` text, `urgency_level` smallint.

**condition_symptoms**: `condition_id` FK, `symptom_id` FK, `weight` numeric. Composite PK. This is the knowledge base the rule engine uses and the seed source for explanations.

**diagnosis_sessions**: `id` PK uuid, `patient_id` FK nullable (allows a logged out trial if you want one), `status` enum (active, completed, abandoned, escalated), `state` jsonb holding extracted symptoms and answers, `emergency_flagged` bool, `started_at`, `completed_at`.

**diagnosis_messages**: `id` PK, `session_id` FK, `role` enum (user, assistant, system), `content` text, `created_at`. Index on `(session_id, created_at)`.

**diagnosis_results**: `id` PK, `session_id` FK, `model_version` varchar, `engine_type` varchar, `disclaimer_version` varchar, `created_at`.

**diagnosis_result_items**: `id` PK, `result_id` FK, `condition_id` FK, `score` numeric, `rank` smallint, `matched_symptom_ids` jsonb, `rationale` text.

Storing `model_version` and `engine_type` on every result is what lets you say in the report which model produced which output. It also means a demo result and a real model result are distinguishable in the database, which is your development rule 14.

### Everything else

**medical_records**: `id` PK, `patient_id` FK, `uploaded_by_user_id` FK, `title`, `record_type` enum, `file_path`, `mime_type`, `file_size`, `created_at`. Files go to disk outside the web root, never into the database, and are served through an endpoint that checks ownership.

**notifications**: `id` PK, `user_id` FK, `type`, `payload` jsonb, `read_at` nullable, `created_at`.

---

## 7. API structure

All under `/api/v1`. FastAPI generates the OpenAPI docs at `/docs`, which is also your API documentation for the report.

### Auth

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register/patient` | public | create patient account |
| POST | `/auth/register/doctor` | public | create doctor account, unverified |
| POST | `/auth/login` | public | returns access and refresh tokens |
| POST | `/auth/refresh` | public | new access token |
| POST | `/auth/logout` | auth | revoke refresh token |
| GET | `/users/me` | auth | current profile |
| PATCH | `/users/me` | auth | update own profile |

### Doctors and search

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | `/specializations` | public | list |
| GET | `/doctors` | public | search with `q`, `specialization`, `city`, `consult_type`, `min_fee`, `max_fee`, `page` |
| GET | `/doctors/{id}` | public | profile |
| PATCH | `/doctors/me` | doctor | edit own profile |
| GET | `/doctors/{id}/availability` | public | weekly template |
| PUT | `/doctors/me/availability` | doctor | replace template |
| GET | `/doctors/{id}/slots?date=` | public | computed free slots for a date |

Free slots are computed, not stored. The availability template minus booked appointments, generated on request. Storing every slot as a row is a common FYP mistake that creates a table with tens of thousands of rows and a cleanup problem.

### Appointments

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/appointments` | patient | book |
| GET | `/appointments` | auth | own list, filtered by role |
| GET | `/appointments/{id}` | participant | detail |
| PATCH | `/appointments/{id}/status` | doctor | confirm, complete, cancel |
| DELETE | `/appointments/{id}` | patient | cancel own |

### Diagnosis

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/diagnosis/sessions` | patient | start, returns session ID and opening question |
| POST | `/diagnosis/sessions/{id}/messages` | owner | send answer, returns next question or completion flag |
| GET | `/diagnosis/sessions/{id}` | owner | transcript and state |
| POST | `/diagnosis/sessions/{id}/complete` | owner | force assessment from current state |
| GET | `/diagnosis/sessions/{id}/result` | owner, or doctor with linked appointment | structured result |
| GET | `/diagnosis/sessions` | patient | history |

The message response shape is the contract that keeps the UI stable across engine changes:

```json
{
  "session_id": "uuid",
  "assistant_message": "How long have you had these symptoms?",
  "suggestions": ["1 to 2 days", "3 to 7 days", "More than a week"],
  "input_type": "choice",
  "is_complete": false,
  "emergency": null,
  "collected": { "symptoms": ["fever", "cough"], "duration_days": null },
  "turn": 2
}
```

When `emergency` is non null it carries the warning text and the UI halts the conversation and shows the urgent care panel. When `is_complete` is true the client fetches the result.

### Video, records, admin

`POST /consultations/{appointment_id}/room` returns `{ room_name, jitsi_domain, display_name, valid_until }`. It checks that the caller is one of the two participants and that the current time is within 15 minutes before the appointment start and 60 minutes after. Outside that window it returns 403.

`POST /records`, `GET /records`, `GET /records/{id}/download` for medical records, ownership checked on every call.

`GET /admin/stats` and `PATCH /admin/doctors/{id}/verify` for the admin page.

### Authorization

A `require_role("doctor")` dependency for role gates, and per resource ownership checks inside the route for anything with an ID in the path. Role checks alone are not enough: without an ownership check, any logged in patient can read any other patient's diagnosis session by changing the ID in the URL. This is the single most common security hole in student healthcare projects and it is worth a line in your report that you closed it.

---

## 8. How the diagnosis module talks to the backend

Concrete walkthrough of one turn.

1. Browser posts `{"content": "I have fever, cough and sore throat"}` to `/diagnosis/sessions/{id}/messages`.
2. The router authenticates, confirms the session belongs to this patient, and loads `state` from the `diagnosis_sessions` row.
3. It calls `engine.extract(text, state)`. Returns symptom codes `fever`, `cough`, `sore_throat`, all of which exist in the `symptoms` table. Anything unrecognised is kept as raw text for the transcript and ignored by the model.
4. `check_red_flags(state)` runs. If a red flag symptom is present, the router writes the emergency message, sets `emergency_flagged`, sets status to escalated, and returns immediately. The classifier is not consulted.
5. `classifier.predict_proba(state)` gives the distribution over conditions.
6. `question_policy.next_question(state, distribution)` picks the unasked symptom with the highest expected entropy reduction and returns the question text and its answer options.
7. If the distribution is confident enough, or the turn cap is reached, `assess(state)` runs instead and the response carries `is_complete: true`.
8. Updated state is persisted, both messages are appended to `diagnosis_messages`, and the response goes back.

Failure handling. If `LlmEngine` raises or exceeds its timeout, the router falls back to `RuleEngine` for that turn and sets `engine_type` on the result to record that it happened. The conversation continues. It does not show an error page in the middle of a demo.

The interface in `interface.py` is the thing to write first, before either engine exists. Everything else depends on it and nothing else changes when the engine improves.

---

## 9. Video consultation architecture

```
Patient browser                          Doctor browser
      |                                        |
      |  GET room name (JWT authenticated)     |
      +------------> FastAPI <-----------------+
      |                                        |
      |  Jitsi external API in iframe          |
      +--------> meet.jit.si <-----------------+
                 (media relay)
```

The room name is generated at booking time as `secrets.token_urlsafe(24)` and stored on the appointment row. It is never derived from the appointment ID. The endpoint that hands it out checks participation and the time window. Both conditions must pass.

Frontend uses `@jitsi/react-sdk` or the plain `external_api.js` script. Configure `startWithAudioMuted`, `prejoinPageEnabled`, and disable the invite and lobby features so the room stays between the two people. Wire the `videoConferenceJoined` and `videoConferenceLeft` events to write `started_at` and `ended_at` on the consultation row, which gives the doctor dashboard a real call duration.

For the demo, have a fallback ready. Two browser windows on the same machine works, but test on the actual demo network beforehand.

---

## 10. Phased roadmap

Ordering note. The brief implies the AI feature comes late. I would build it second, right after authentication. It is the graded contribution, it has the most unknowns, and it depends on almost nothing else. Doctor search and appointments are well understood work that can be finished under time pressure. An information gain policy cannot.

Nothing in phases 2 onwards starts until you say so.

### Phase 0: skeleton and environment

Repository layout, Docker Compose with Postgres, FastAPI app that starts and serves `/health`, Vite and React app that renders a placeholder home page, `.env.example` with every variable named and no values, `.gitignore` covering `.env`, `ml/data/raw/`, and `artifacts/`.

Depends on nothing. Result: `docker compose up` gives a database, `uvicorn` serves `/docs`, `npm run dev` serves the frontend. Test: clone the repository into a fresh directory and follow the README from scratch. If a step is missing, fix the README now rather than rediscovering it the week before submission.

### Phase 1: authentication and roles

Alembic migration for users, patients, doctors, specializations. Registration and login, bcrypt hashing, JWT issue and refresh, `require_role` dependency, `ProtectedRoute` on the frontend, three empty dashboards that differ only by role, seed script for one admin and a few specializations.

Files: `models/user.py`, `models/doctor.py`, `core/security.py`, `routers/auth.py`, `dependencies.py`, `services/auth_service.py`, `context/AuthContext.tsx`, `routes/ProtectedRoute.tsx`, `pages/public/Login.tsx`, `pages/public/Register.tsx`.

Test: register as patient, log in, land on the patient dashboard. Then paste the doctor dashboard URL and get redirected. Then call a doctor only endpoint with the patient token using curl and get a 403. The second test is the one that matters; route guards in React are cosmetic, the API is the real boundary.

### Phase 2: diagnosis engine, rule based

The Protocol in `interface.py`, the state dataclass, `RuleEngine`, `red_flags.py`, seeded `symptoms`, `conditions` and `condition_symptoms` tables, the session and message endpoints, and the full chat UI including typing indicator, suggestion chips, transcript and result panel.

No machine learning yet. Deterministic question order, weighted symptom matching for ranking. This is deliberate: it proves the interface, the API shape and the UI work, so that phase 3 changes one file.

Test: full conversation ends in a structured result. A conversation that mentions chest pain halts on turn one with the emergency panel. The transcript reloads correctly after a page refresh.

### Phase 3: the model

Dataset selection and documentation in `ml/README.md`, including licence and the provenance limitation from section 2. Exploration notebook. Baselines: logistic regression, decision tree, random forest, with a stated comparison. Information gain question policy. Serialised artifact plus `version.json`. `classifier.py` loads it, `question_policy.py` uses it, and the engine switches from fixed question order to the learned policy.

Depends on phase 2. Test: same conversations as phase 2 produce sensible results through the new path, average turns to confident answer drops compared to the fixed order, and the entropy per turn plot goes in the report. Held out evaluation reported as top-1 and top-3.

### Phase 4: doctors and search

Doctor profile editing, availability template, public directory with filters and pagination, doctor detail page, Consult a Doctor button on the assessment result carrying `diagnosis_session_id` into the booking flow.

Test: filters narrow correctly, an unverified doctor does not appear in search, the session ID survives the navigation.

### Phase 5: appointments

Slot computation, booking with the unique constraint enforced, patient and doctor appointment lists, status transitions, cancellation rules.

Test: two concurrent bookings of the same slot, one succeeds and one gets a clean 409 rather than a 500. Booking a past date is rejected by the API, not only by the date picker.

### Phase 6: video

`video_service.py`, the room endpoint with its time window, the Jitsi iframe component, join and leave events writing to the consultation row, call status display.

Test: both participants join from two machines. A third account with the room name still gets 403 from the endpoint. Joining 3 hours early is refused.

### Phase 7: records, notifications, admin, polish

File upload with type and size validation, ownership checked download, in-app notifications, the single admin page, health information articles, responsive pass on every page, seed data for the demo, and `docs/demo-script.md` written as the exact click path for the examiner session.

Test: run the demo script end to end on a clean database, twice, with someone else driving.

---

## 11. Things to decide before phase 1

- Which language model, if any, is available to you. This determines whether `LlmEngine` exists at all. The rule engine covers the project without one.
- The dataset. Phase 3 cannot be scheduled until the data is chosen and its limits are written down.
- Your actual submission deadline, which decides how much of phase 7 is real.
