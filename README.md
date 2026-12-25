# Nexus — AI Productivity Dashboard

Nexus is an AI-powered productivity dashboard designed to bring everyday planning and task management into one place. Through a conversational interface powered by Google Gemini, users can naturally describe tasks, events, and goals, which Nexus extracts and organizes into a structured dashboard.

Alongside AI-assisted task management, Nexus includes a calendar, budget tracker, conversation history, and productivity overview — all within a personalized, notebook-inspired interface.

**Built with:** Python, Flask, SQLite, JavaScript, HTML/CSS, and the Google Gemini API.

---

## Features

### AI-Powered Task Management
- Conversational AI assistant powered by Google Gemini.
- Automatic classification and extraction of multiple tasks from a single message.
- Organizes information into Todos, Events, and Goals.
- Date and time extraction and normalization.
- Context-aware responses using dashboard information and recent conversation history.
- Dashboard updates dynamically without requiring a page refresh.

### Productivity Dashboard
- Centralized overview of tasks, upcoming events, and goals.
- Interactive task completion tracking.
- Overdue task tracking.
- Daily summary with upcoming events, incomplete tasks, and completed-task counts.
- Calendar with event visualization.
- Built-in clock and Pomodoro timer.

### Budget Tracking
- Monthly budget management.
- Expense tracking with categories and dates.
- Remaining budget and spending summaries.
- Category-wise spending breakdown.
- Spending insights and expense history.
- Delete expense records.

### Conversation History
- Persistent record of previous conversations.
- View earlier user messages and assistant responses.
- Summary statistics for stored conversations and tasks.

---

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend logic |
| Flask | Web framework and API routes |
| PostgreSQL / SQLite | Multi-user production / local development |
| Google Gemini API (`google-genai`) | AI classification and responses |
| HTML5 / CSS3 | Structure and styling |
| JavaScript | Dynamic dashboard interactions |
| Fetch API | Frontend-backend communication |
| PyPI dependencies | Environment and utility libraries |

---

## Project Structure

```text
Nexus/
│
├── static/
│   ├── css/
│   │   ├── common.css
│   │   ├── dashboard.css
│   │   ├── history.css
│   │   └── budget.css
│   │
│   ├── js/
│   │   ├── chat.js
│   │   ├── calendar.js
│   │   ├── clock.js
│   │   ├── budget.js
│   │   ├── budget_widget.js
│   │   └── navbar.js
│   │
│   └── images/
│
├── templates/
│   ├── index.html
│   ├── history.html
│   ├── budget.html
│   ├── analytics.html
│   └── settings.html
│
├── data/
│   └── dashboard_history.db
│
├── app.py
├── ai.py
├── database.py
├── task_service.py
├── history_service.py
├── calendar_service.py
├── budget_service.py
├── chat.py
├── config.py
├── utils.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

*The database file is generated locally and should not be committed to the repository.*

---

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/aparajaya18-star/Nexus.git
cd Nexus
```

### 2. Create a virtual environment

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows**
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_api_key_here
```

Replace the placeholder with your Google Gemini API key.

### 5. Run the application

```bash
python app.py
```

Open your browser and visit:

```text
http://127.0.0.1:5000
```

Use Python 3.13. Local development creates the SQLite directory and database automatically.
Register at /register. New passwords need 10–256 characters and a digit or symbol.
Use the menu to sign out or change your password in Settings.

On /login, choose **Try as guest** for an isolated 24-hour workspace with five successful
chat replies. Refreshing keeps the allowance. Registering keeps the guest data. Signing
in to an existing account discards the trial data. Expired trials are inaccessible and
cleaned up when a new trial starts or a guest signs in. Guest replies are capped at five per session and five per network per UTC day. People
on the same campus Wi-Fi may share that allowance.

Use **Set Timer → Test sound** to preview the two-pulse browser alert. When time runs out the alert repeats for up to ten seconds or until you press Continue. Keep the
dashboard open while the timer runs. Suspended tabs can delay the alert.

Each account starts with its own empty dashboard. The development signing key changes
on restart unless you set SECRET_KEY. User accounts and saved records persist.

Back up existing SQLite files before upgrading. Legacy records stay under the reserved
local account. To give those records a password, run `flask --app app protect-local`
once with the same DATABASE_PATH as the server and sign in as `local`. For the preview
database use `DATABASE_PATH=data/preview.db .venv/bin/flask --app app protect-local`.
The command prompts privately and cannot replace an existing password.
Never expose development mode to the network.

### Task changes

Use the × beside a task or send “Delete [exact title]”, “Cancel [exact title]”
or “Delete #123”. Duplicate titles prompt for an ID. Deletion removes the live task
and its calendar entry. History preserves the conversation and the task details at
each change, most recent first. Older records retain their original messages, but
previous versions of titles and dates cannot be reconstructed.

## Free preview with Render and Neon

1. Create a [Neon Free](https://neon.com/pricing) PostgreSQL project near Singapore.
   Open **Connect** and copy the direct connection string, including its TLS options.
   Keep it private. Use the direct endpoint because Nexus configures PostgreSQL session
   options. The local SQLite database stays local.
2. In Render choose **New → Blueprint** and select this repository and branch. Confirm
   [render.yaml](render.yaml) shows just one **Free** web service and no Render database.
   Discard any unsubmitted Blueprint preview that still shows paid resources.
3. Provide DATABASE_URL (the Neon connection string) and GEMINI_API_KEY (from a
   Gemini Free Tier project) when prompted. Render generates SECRET_KEY. Never put
   credentials in Git. The default shared timezone is Asia/Kolkata.
4. The service runs `bash start.sh`, which initializes missing tables on each start
   before launching Gunicorn. Auto-deploy is off. Deploy new commits manually.
5. Verify /health, sign-up, guest mode and persistence across restarts. Check the
   trusted proxy hop setting from two networks. Make periodic database exports.

[Render Free](https://render.com/docs/free) sleeps after 15 minutes of inactivity.
The first request after idle time can be slow. Its local disk is temporary. Render's
own free PostgreSQL expires after 30 days, so this Blueprint uses external PostgreSQL.
Check free allowances for Render, Neon and Gemini. Use free-only projects without
billing enabled if you want to avoid overage charges. Registration is open by default.

### Gemini usage controls

| Setting | Default | Counted requests |
| --- | ---: | --- |
| GEMINI_RPM | 10 | Whole deployment per minute |
| GEMINI_DAILY | 500 | Whole deployment per UTC day |
| GEMINI_USER_DAILY | 50 | Each signed-in account per UTC day |
| GEMINI_NETWORK_DAILY | 150 | All accounts and guests per network per UTC day |
| GEMINI_GUEST_DAILY | 10 | Guest calls per network per UTC day |

These are application defaults. Compare them with your Gemini project's actual limits and
adjust the Blueprint before launch. A classification and a conversational response can cost
two calls. Failed attempts count toward AI limits. A failed chat consumes no guest reply.
Direct task commands that skip Gemini consume no AI quota. Rejections return HTTP 429
and a Retry-After header for the request limits. Windows use UTC boundaries. Quotas
measure calls, not tokens or spend. Configure provider usage alerts separately.

Workers share atomic database counters. The network key is a keyed hash of the client IPv4
address or IPv6 /64. TRUSTED_PROXY_HOPS defaults to 0 for direct connections. The Blueprint
assumes one trusted forwarding hop. Only use a positive value behind the corresponding
trusted proxy. Keep the origin private.

## Manual deployment

Serve behind HTTPS. Registration is open to anyone who can reach the site.
Account recovery is not available in this release.

1. Install requirements and provision PostgreSQL. Configure automated backups.
   Existing local SQLite data is not copied to PostgreSQL.
2. Set NEXUS_ENV=production, GEMINI_API_KEY, DATABASE_URL and SECRET_KEY in the host's
   secret manager. Use a PostgreSQL URI with verified TLS. Generate a random SECRET_KEY
   once with `python -c "import secrets; print(secrets.token_hex(32))"`. Share it
   across workers. Set APP_TIMEZONE to one IANA zone (default UTC).
3. When migrating from HTTP Basic authentication, keep the original NEXUS_USERS mapping
   for the first init-db run to import existing account hashes and ownership. Remove
   it after import. New registrations use independent, random owner IDs.
4. Run `flask --app app init-db` once before launching workers. It creates missing tables
   and can be rerun. It does not migrate arbitrary existing PostgreSQL schemas.
5. Use the Procfile or run `gunicorn app:app --workers 2 --timeout 90 --bind "0.0.0.0:${PORT:-8000}"`.
   Configure GET /health as the readiness probe. Expect 200 when the tasks table is
   accessible and 503 otherwise. Verify that anonymous GET /task returns 401.
6. Test two accounts, a real Gemini request, and persistence across a restart before launch.

### Regression tests

Run `node --test tests/*.test.js` for the timer and fallback checks.

Run `python -m unittest discover -s tests -v` for temporary SQLite tests with mocked Gemini.
To test PostgreSQL set NEXUS_TEST_DATABASE_URL to an **empty disposable** database.
The tests write fixtures. GitHub Actions runs both backends and a Gunicorn smoke test.


---

## How It Works

1. The user submits a natural-language message through the chat interface.
2. Gemini processes the message and extracts relevant information.
3. Extracted items are classified as Todos, Events, or Goals.
4. Relevant dates and times are normalized into a consistent format.
5. The extracted information is stored in the configured database.
6. The dashboard retrieves and displays the updated information.
7. The assistant generates a response using the available dashboard context and recent conversation history.
8. The interaction is saved in conversation history.

---

## Future Improvements

- Dashboard analytics and productivity insights.
- Customizable application settings.
- Smart reminders and notifications.
- Recurring task support.
- External calendar integration.
- Password recovery and individual user profiles.
- AI-assisted daily planning.

---

## Author

**Aparajaya**

[GitHub](https://github.com/aparajaya18-star)