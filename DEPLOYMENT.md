# Deploying MedAssist

## Current setup: no card needed (Vercel + Vercel + Neon)
Render asked for a payment card, so the backend runs on Vercel too. Where this differs from
the Render notes below, this section wins.
- Two Vercel projects from the same repository: Root Directory `backend` (API) and `frontend` (site).
- `backend/vercel.json` pins Singapore and runs `alembic upgrade head` on every build.
- Set `MAX_UPLOAD_MB=4`: Vercel rejects request bodies over 4.5 MB.
- The rate limiter counts per server instance, so it is weaker than on a single server.
- Vercel Hobby is for non-commercial use only. A real client launch needs a paid plan.

---

Stack: **Vercel** (React frontend) + **Render** (FastAPI backend) + **Neon** (PostgreSQL).
All three have a free plan. Uploaded documents are stored encrypted inside PostgreSQL
(`STORAGE_BACKEND=database`), so no server disk is needed.

## Free plan limits to know
- Render free web services sleep after 15 minutes without traffic. The next request takes 30-60 seconds.
  Upgrading to Starter (about $7/month) removes this.
- Neon free gives about 0.5 GB. Each document is at most 5 MB, so keep an eye on usage.
- Render free has no shell. Run one-off commands (admin account) from your own computer against the Neon URL.

## One-time setup
1. **GitHub.** Create a private repository and push this project. `.env` files, databases, uploads
   and videos are already in `.gitignore`.
2. **Neon.** Create a project, copy the *pooled or direct connection string* (it ends with `?sslmode=require`).
3. **Render.** New > Blueprint > pick the repository. It reads `render.yaml`. When asked, fill in:
   - `DATABASE_URL` = the Neon string
   - `DATA_ENCRYPTION_KEY` = run `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
     **Save this key somewhere safe. Without it, stored CNICs and documents cannot be read.**
   - `CORS_ORIGINS` and `FRONTEND_URL` = your Vercel address (you get it in step 4; edit these afterwards)
   - `LLM_API_KEY` (optional, a Groq key from console.groq.com; switches on the AI assistant)
4. **Vercel.** Import the same repository, set *Root Directory* to `frontend`, and add
   `VITE_API_BASE_URL = https://<your-render-service>.onrender.com/api/v1`. Deploy.
5. Go back to Render and set `CORS_ORIGINS` and `FRONTEND_URL` to the Vercel address
   (`https://....vercel.app`, https, no trailing slash). The service restarts.

The API refuses to start in production with SQLite, DEBUG on, a localhost/http CORS origin,
rate limiting off or disk storage, so a misconfiguration fails loudly instead of running unsafely.

## Create the admin account (once)
Run on your own computer, with the Neon URL, so no password is ever stored in code:

    cd backend
    set DATABASE_URL=postgresql://...neon...?sslmode=require      (PowerShell: $env:DATABASE_URL="...")
    set DATA_ENCRYPTION_KEY=<the same key as Render>
    set JWT_SECRET_KEY=<any 32+ characters>  &  set JWT_REFRESH_SECRET_KEY=<any 32+ characters>
    python -m seeds.create_admin

It asks for the email and a hidden password.

## Symptom questionnaire data (optional)
The guided symptom check needs its reference data. `python -m seeds.demo_knowledge_base` loads a small
**placeholder** set (it says so on screen). Do not present it as clinically validated.
Never run `seeds.demo_all`: it creates demo doctors and passwords.

## Updating the live site
Edit code in Claude Code, then `git add . && git commit -m "message" && git push`.
Vercel and Render both redeploy automatically from the `main` branch. The backend runs
`alembic upgrade head` on every start, so new migrations apply by themselves.

## Backups
Neon keeps point-in-time history on the free plan for a short window. For anything important, also take a
periodic `pg_dump` of the database. Documents live in the same database, so one dump covers everything.
Back up `DATA_ENCRYPTION_KEY` separately: a database backup without it cannot be decrypted.

## What is not configured by default
- Email (SMTP): without it, verification and reset emails are not delivered.
- SMS / phone OTP (Twilio): disabled.
- PMDC: there is no public API. Admins verify manually.
- Custom domain: not purchased. Add one in Vercel when you choose to.
