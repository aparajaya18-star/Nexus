# Nexus

**[Open Nexus ↗](https://nexus-i29q.onrender.com)** · [Run locally](#run-locally) · [Deployment guide](DEPLOYMENT.md)

Nexus is a student planner that turns chat messages into tasks, deadlines, and calendar events. It also helps you track spending and time your study sessions.

## Try it

Choose **Try as guest** on the sign-in page. Start with a message like this, then change your plans in the same chat.

> My calculus assignment is due Friday at 5 pm, and I need to buy notebooks.
>
> Move the calculus assignment to Monday at 10 am.
>
> I bought notebooks.

The deadline appears on your calendar. Buying notebooks goes on your to-do list. History keeps a record of what changed, even if you cancel a task later.

Guest workspaces last 24 hours. You get up to five replies, shared with other guests on your network. **Create an account** to keep your guest work. Signing in to an existing account discards it.

## Beyond chat

- **Study timer** — Run a 25-minute Pomodoro session with 5- or 10-minute breaks.
- **Budget tracker** — Set a monthly budget, log expenses, and compare spending across custom categories.
- **Daily overview** — Check upcoming events, unfinished tasks, and overdue work.

## Run locally

You'll need Python 3.13 and a [Gemini API key](https://aistudio.google.com/apikey).

```sh
git clone https://github.com/aparajaya18-star/Nexus.git
cd Nexus
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env` and optionally set `APP_TIMEZONE` to your local time zone. Run `python app.py` and open [localhost:5000](http://127.0.0.1:5000).

Nexus uses Flask, vanilla JavaScript, and Google Gemini. SQLite initializes automatically for local development. The [deployment guide](DEPLOYMENT.md) covers PostgreSQL, Render, usage limits, and tests.
