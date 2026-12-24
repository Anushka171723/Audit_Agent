# Deploying to Render (one free web service)

The FastAPI backend serves the built React app, so the site, the API and the login cookie all live on one
origin. Nothing here deploys by itself: you create the service in Render and set the values below.

## 1. Before you start

- A **MongoDB Atlas** cluster and its connection string. In Atlas, *Network Access* must allow Render. A free
  Render service has no fixed IP, so add `0.0.0.0/0` (anywhere); the database user's password is the protection.
- A **Groq API key**.
- This repo pushed to GitHub.

## 2. Create the service

1. Render dashboard → **New → Blueprint** → pick this repository. Render reads `render.yaml`
   (free plan, build `bash render-build.sh`, start `uvicorn … --port $PORT`, health check `/health`).
2. When asked for the secret values, enter them (see the table). They are stored in Render, never in git.
3. **Apply**. The first build takes a few minutes (it installs the backend and builds the frontend).

Prefer to click it together instead of a Blueprint? New → **Web Service**, runtime **Python 3**, plan **Free**,
build command `bash render-build.sh`, start command
`cd backend && python -m uvicorn audit_agent.main:app_factory --factory --host 0.0.0.0 --port $PORT`,
health check path `/health`, then add the same environment variables.

## 3. Environment variables (names you must set)

| Name | Who sets it | Value |
|---|---|---|
| `MONGODB_URI` | **you** (dashboard) | Your Atlas connection string |
| `GROQ_API_KEY` | **you** (dashboard) | Your Groq key |
| `JWT_SECRET` | Render generates it (`generateValue`) | Any random string of 32+ characters. Keep it stable: changing it logs everyone out |
| `COOKIE_SECURE` | in `render.yaml` | `true` (the site is HTTPS) |
| `PORT` | Render | Set automatically; the start command uses it |
| `APP_ENV` | in `render.yaml` | `production` (Render also sets `RENDER`, which does the same) |
| `PYTHON_VERSION` | in `render.yaml` | `3.12.8` |
| `MONGODB_DB` | in `render.yaml` | `audit_agent` (optional) |

If a required one is missing the service stops at start-up and the log says which names are missing (never their values).
Optional extras: `GROQ_MODEL`, `SESSION_HOURS`, `MAX_UPLOAD_MB`. All names are listed in `backend/.env.example`.

## 4. Check it

Open `https://<your-service>.onrender.com/health`. You should see
`{"status":"ok","database":"yes","ocr":"no"}`. `database: no` means the Atlas string or its network access is wrong.

## 5. Demo account for reviewers (run on your own computer)

Render's free plan has no shell, so create the demo user from your machine against the same Atlas database.
Choose your own email and password; there is no default one:

```bash
cd backend
export MONGODB_URI='<same Atlas string as on Render>' MONGODB_DB=audit_agent
export DEMO_EMAIL='<reviewer email>' DEMO_PASSWORD='<a password you choose, 8+ chars>'
python -m audit_agent.seed_demo
```

It creates the account (an existing one is left untouched, its password is not changed) and loads the 10 sample
invoices once. Nothing is printed except "Demo account: created/exists. Sample invoices: loaded/already loaded."
Give reviewers the email and password through a private channel; do not put them in the repo or the README.

## 6. OCR on free Render (read this)

The free Python environment has **no Tesseract** program, and installing system packages needs Docker or a paid
plan with a custom image. So on this deployment:

- **Text PDFs work** (their text is read directly, no OCR), and so do the sample invoices.
- **Photos and scanned PDFs** return a clear message: *"OCR is unavailable on this deployment … Upload a PDF that
  contains selectable text instead."* (HTTP 503, shown in the UI; in a batch, that file's row carries the message).
- `/health` reports `"ocr": "no"` so you can see it. If Tesseract is ever present the check turns to `yes` by itself.

## 7. Things to expect on the free plan

- The service **sleeps after ~15 minutes idle**; the first request afterwards takes about a minute to wake it.
- The disk is **temporary**: uploaded files vanish on restart. Invoices, users and audit history live in Atlas and persist.
- One instance only, which the app expects (the sample loader's lock is per process).
- `autoDeploy` is off in `render.yaml`: after pushing changes, press *Manual Deploy* in Render to release them.
