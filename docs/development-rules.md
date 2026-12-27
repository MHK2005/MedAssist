# Development rules

Solo project. These are rules I hold myself to, not team process.

## Git

Main stays runnable. If main is broken, fixing it comes before new work.

Feature branches named `phase<N>/<short-description>`, for example
`phase1/jwt-auth`. Branching alone is worth it even with no one to review:
it makes "throw this away and start over" a cheap decision.

Small commits with messages that say what changed and why. In March I
will not remember why I did something in November, and the commit log is
the cheapest place to leave that note.

Before merging, read the full diff. Not the files, the diff.

Tag the end of each phase (`phase-0`, `phase-1`). If a later change breaks
something, the last known good state is one command away.

## Secrets

`.env` is never committed. It is in `.gitignore` from the first commit.

`.env.example` contains variable names and comments only, never values.

No API key, password or token is ever hard-coded, and none goes in a
`VITE_` variable, because Vite ships those to the browser.

If a secret is ever committed, rotate it. Deleting the commit is not
enough.

## Database

Keep the schema as small as the feature needs. Every table added is a
table to migrate, seed, test and explain in the viva.

One migration per schema change, with a description that reads as a
sentence. Every migration gets a working `downgrade()`, tested once.

Never edit a migration that has already been applied. Write a new one.

Run migrations on a scratch database before the development one when the
change touches existing data.

## Code

Keep modules small. A file doing one job is easier to change six months
later and easier to explain at a whiteboard.

Avoid abstraction that has no second use case yet.

No microservices. The diagnosis engine is a Python package inside the
FastAPI application.

Diagnosis logic never enters a React component. The frontend renders what
the API returns and makes no medical decisions of its own.

Validate input at the API boundary with Pydantic. Check ownership inside
every route that takes an ID, because a role check alone lets any patient
read another patient's session by changing the URL.

Finish a vertical slice before starting the next one: model, then
endpoint, then UI, then it works. Building all the models, then all the
endpoints, then all the screens produces months of work that cannot be
demonstrated or tested until the very end.

## AI and ML

No fabricated accuracy figures, ever, including in slides and interim
reports.

No fake model output. Where a feature is not built, the interface says so
rather than returning invented data.

Every trained model has a version string, written into the artifact
directory and onto every result that model produces.

Training and evaluation are reproducible: fixed random seeds, the split
committed or derivable, and the notebook runnable start to finish.

Evaluation reports top-1 and top-3 recovery plus differential overlap,
with the dataset's synthetic origin stated alongside.

## Writing things down

Decisions go in `docs/` when they are made, not at submission time. The
report is assembled from these documents, so every hour spent here is an
hour not spent later reconstructing reasoning from memory.
