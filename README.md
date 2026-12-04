# INTERVIEWIQ

AI-powered Interview Preparation System built with **HTML, CSS, JavaScript, Bootstrap 5**, **Python Flask**, **MySQL**, and the **Google Gemini API**.

---

## Project Architecture

```text
INTERVIEWIQ/
├── app/
│   ├── __init__.py              # Flask app factory, extensions, error handlers, CLI commands
│   ├── config.py                # Dev / Test / Prod configs loaded from .env
│   ├── extensions.py            # SQLAlchemy, Migrate, LoginManager, CSRFProtect, Limiter
│   ├── models/                  # MySQL ORM models (users, resumes, interviews, skills, milestones)
│   ├── blueprints/              # Modular routes: main, auth, dashboard, interview, resume
│   ├── services/                # Business logic & Gemini API integration layer
│   ├── utils/                   # Validators, decorators, file security, JSON helpers
│   ├── templates/               # Jinja2 HTML templates
│   └── static/                  # Dark-navy & blue CSS design tokens and JS modules
├── tests/                       # Pytest test suite
├── uploads/resumes/             # Private storage for uploaded resumes
├── schema.sql                   # Complete MySQL 8.0+ database schema
├── .env.example                 # Environment variable template (copy to .env)
├── .gitignore
├── requirements.txt
└── run.py                       # Application entry point
```

---

## Step-by-Step Setup Guide

### 1. Create a Python Virtual Environment & Install Dependencies

Open PowerShell inside the `INTERVIEWIQ` folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry activating `.venv`.

---

### 2. Install & Configure MySQL Server

1. **Install MySQL Community Server (8.0+)** on Windows (from the official MySQL Installer) and ensure the MySQL Windows service is running.
2. **Create the database and a dedicated application user** using `mysql` CLI or MySQL Workbench:

```sql
CREATE DATABASE IF NOT EXISTS interviewiq
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'interviewiq_user'@'localhost' IDENTIFIED BY 'YOUR_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON interviewiq.* TO 'interviewiq_user'@'localhost';
FLUSH PRIVILEGES;
```

3. **Apply the database schema** from `schema.sql`:

```powershell
mysql -u interviewiq_user -p interviewiq < schema.sql
```

*(Or open `schema.sql` in MySQL Workbench and execute the script.)*

---

### 3. Obtain a Google Gemini API Key

1. Visit **Google AI Studio**: `https://aistudio.google.com/apikey`
2. Sign in with your Google account and click **Create API Key**.
3. Keep the key private — never paste it into source code or commit it to Git.

---

### 4. Configure Environment Variables (`.env`)

1. Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

2. Generate a strong Flask `SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

3. Open `.env` and fill in your values:

```ini
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=<paste-generated-hex-key>

DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=interviewiq
DB_USER=interviewiq_user
DB_PASSWORD=<your-mysql-password>

GEMINI_API_KEY=<your-gemini-api-key>
GEMINI_MODEL=gemini-2.5-flash
```

> **Optional Offline Preview (before MySQL is installed):**
> You can temporarily set `DATABASE_URL=sqlite:///instance/interviewiq_dev.db` in `.env` and run `flask init-db` to test pages and authentication locally before switching back to MySQL.

---

### 5. Verify Database & Run INTERVIEWIQ

```powershell
# Verify database connectivity
flask check-db

# (Optional) Seed a demo student account using DEMO_USER_EMAIL & DEMO_USER_PASSWORD in .env
flask seed-demo

# Start the Flask development server
python run.py
```

Open `http://127.0.0.1:5000` in your browser, and check `http://127.0.0.1:5000/api/health` to confirm `"database": "connected"` and `"gemini_configured": true`.

---

## Development Roadmap

- **Phase 1 (Complete):** Project architecture, Flask factory, MySQL `schema.sql`, ORM models, `.env.example`, `.gitignore`, prototype migration.
- **Phase 2 (Next):** Bootstrap 5 template inheritance (`layouts/`, `partials/`), upgraded UI/UX, enhanced auth & profile settings.
- **Phase 3:** Gemini-powered AI Interview Module (adaptive Q&A, rubric scoring, voice input, session reports).
- **Phase 4:** Resume Analyzer (PDF/DOCX upload, ATS scoring, skill-gap detection, resume-based interviews).
- **Phase 5:** Performance Dashboard upgrades (Chart.js score trends, skill radar, study milestone CRUD).
- **Phase 6:** Full automated test suite & security hardening.
