# Demo script

The exact click path for the examiner session. About 12 minutes.

## Before the session

1. `reset-demo.bat`. Fresh database, fresh video appointment starting in 10
   minutes. Run it no earlier than 5 minutes before you present.
2. `start-backend.bat`, then `start-frontend.bat` in a second window.
3. Open two browser windows side by side. One normal, one private, so two
   people can be signed in at once.
4. Test the video on the room's actual network beforehand.

All demo passwords are `demo1234`.

## 1. Access control (1 minute)

Point: the security boundary is the API, not the menu.

- Private window: log in as `patient@example.com`.
- Type `/doctor/dashboard` in the address bar. You are sent back.
- If asked how this is enforced, show `backend/tests/test_auth.py`, the
  test that a patient token on a doctor route returns 403.

## 2. The AI assessment (4 minutes)

Point: this is the contribution.

- Start an assessment. Type: `I have fever, cough and sore throat`.
- Show the "Noted:" line. The system says what it understood.
- Answer the follow-ups. It asks one thing at a time.
- Show the result: possible conditions, the symptoms behind each, next
  steps, warning signs, and the engine and model labels in the footer.
- Start a new one. Type: `severe chest pain`. It stops at once, shows the
  urgent-care panel and no condition list. Explain that this check is fixed
  code that runs before any model.

## 3. Handoff to a doctor (2 minutes)

- On a result, click Consult a doctor. The specialty filter is already set.
- Open a doctor, choose a time, book.
- Normal window: log in as `sana.rehman@example.com`. Accept the request.
- Click View assessment. The doctor sees the conversation that led here.

## 4. Video consultation (2 minutes)

- Both windows: go to Appointments. The appointment seeded by
  `reset-demo.bat` shows Join video call.
- Join from both. Show camera, microphone and Leave call.
- If the embedded call drops after 5 minutes, that is the free server's
  limit. Use Open in a new tab.

## 5. Records and admin (1 minute)

- Patient: upload a PDF under Medical records.
- Doctor: Patient records on the appointment. The file is there.
- Log in as `admin@example.com`. Show the statistics and verify a doctor.

## 6. The ML evaluation (2 minutes, only if the model is trained)

- Show `ml/reports/simulation-*.png`: top-1 recovery per question asked,
  information gain against a fixed order and random questions.
- Say plainly: DDXPlus is synthetic, so this measures recovery of the
  generator's labels, not diagnostic accuracy.
