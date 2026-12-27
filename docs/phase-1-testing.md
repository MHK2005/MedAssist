# Phase 1 testing

## Setup

```bash
docker compose up -d db

cd backend
source .venv/bin/activate
pip install -r requirements-dev.txt

alembic upgrade head

ADMIN_PASSWORD='change-this-now' python -m seeds.create_admin

uvicorn app.main:app --reload --port 8000
```

## Automated tests

```bash
cd backend
pytest -v
```

Runs against a temporary SQLite file, so Docker does not need to be up.

## curl

Set a base first:

```bash
BASE=http://localhost:8000/api/v1
```

### 1. Register a patient

```bash
curl -s -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{
    "role": "patient",
    "email": "aisha@example.com",
    "password": "testpass123",
    "full_name": "Aisha Khan",
    "city": "Karachi",
    "date_of_birth": "1998-04-12"
  }' | python3 -m json.tool
```

Expect 201 with an access token, a refresh token, and a user object whose
`patient_profile` is populated and whose `doctor_profile` is null.

### 2. Register a doctor

```bash
curl -s -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{
    "role": "doctor",
    "email": "dr.rehman@example.com",
    "password": "testpass123",
    "full_name": "Dr Sana Rehman",
    "specialty": "cardiology",
    "license_number": "PMDC-12345",
    "experience_years": 9,
    "consultation_fee": "2500.00",
    "city": "Karachi"
  }' | python3 -m json.tool
```

Expect 201 with `doctor_profile.is_verified` false.

### 3. Log in and capture the token

```bash
PATIENT_TOKEN=$(curl -s -X POST $BASE/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"aisha@example.com","password":"testpass123"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

DOCTOR_TOKEN=$(curl -s -X POST $BASE/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"dr.rehman@example.com","password":"testpass123"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')
```

### 4. Current user

```bash
curl -s $BASE/auth/me -H "Authorization: Bearer $PATIENT_TOKEN" | python3 -m json.tool
```

Expect 200 with the patient record and no password field anywhere.

### 5. The tests that matter

These are the ones to run in front of an examiner, because they prove the
boundary is on the API and not only in the React router.

```bash
# Doctor reaches a doctor route: 200
curl -s -o /dev/null -w '%{http_code}\n' $BASE/doctors/me \
  -H "Authorization: Bearer $DOCTOR_TOKEN"

# Patient token on a doctor route: 403
curl -s -o /dev/null -w '%{http_code}\n' $BASE/doctors/me \
  -H "Authorization: Bearer $PATIENT_TOKEN"

# No token at all: 401
curl -s -o /dev/null -w '%{http_code}\n' $BASE/doctors/me

# Garbage token: 401
curl -s -o /dev/null -w '%{http_code}\n' $BASE/auth/me \
  -H "Authorization: Bearer not-a-real-token"
```

### 6. Refresh token cannot act as an access token

```bash
REFRESH=$(curl -s -X POST $BASE/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"aisha@example.com","password":"testpass123"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["refresh_token"])')

# 401, because /me requires a token with type "access"
curl -s -o /dev/null -w '%{http_code}\n' $BASE/auth/me \
  -H "Authorization: Bearer $REFRESH"

# 200, and returns a fresh pair
curl -s -X POST $BASE/auth/refresh \
  -H 'Content-Type: application/json' \
  -d "{\"refresh_token\":\"$REFRESH\"}" | python3 -m json.tool
```

### 7. Rejections

```bash
# Duplicate email, different case: 409
curl -s -o /dev/null -w '%{http_code}\n' -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"role":"patient","email":"AISHA@example.com","password":"testpass123","full_name":"Someone Else"}'

# Unknown specialty: 422
curl -s -X POST $BASE/auth/register -H 'Content-Type: application/json' \
  -d '{"role":"doctor","email":"x@example.com","password":"testpass123","full_name":"Test","specialty":"wizardry","license_number":"X-1"}'

# Password with no digits: 422
curl -s -o /dev/null -w '%{http_code}\n' -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"role":"patient","email":"y@example.com","password":"allletters","full_name":"Test"}'

# Requesting the admin role: 422
curl -s -o /dev/null -w '%{http_code}\n' -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"role":"admin","email":"z@example.com","password":"testpass123","full_name":"Test"}'
```

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Checks:

1. Register a patient at `/register`. You land on `/patient/dashboard` with your name shown.
2. Open `/doctor/dashboard` in the URL bar. You are redirected back to the patient dashboard.
3. Log out, then open `/patient/dashboard`. You are redirected to `/login`, and after logging in you land back on the dashboard you asked for.
4. Refresh the page while signed in. The session survives, because the token in storage is revalidated against `/auth/me` on load.
5. Register a doctor. The unverified banner appears on the doctor dashboard.
