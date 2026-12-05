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
- Edit and delete expense records.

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
| SQLite | Persistent data storage |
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
python3 -m venv venv
source venv/bin/activate
```

**Windows**
```bash
python -m venv venv
venv\Scripts\activate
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

The SQLite database is initialized automatically when the application starts, provided the `data/` directory exists.

---

## How It Works

1. The user submits a natural-language message through the chat interface.
2. Gemini processes the message and extracts relevant information.
3. Extracted items are classified as Todos, Events, or Goals.
4. Relevant dates and times are normalized into a consistent format.
5. The extracted information is stored in the SQLite database.
6. The dashboard retrieves and displays the updated information.
7. The assistant generates a response using the available dashboard context and recent conversation history.
8. The interaction is saved in conversation history.

---

## Future Improvements

- Dashboard analytics and productivity insights.
- Customizable application settings.
- Smart reminders and notifications.
- Natural-language task editing and deletion.
- External calendar integration.
- User authentication and individual user profiles.
- AI-assisted daily planning.

---

## Author

**Aparajaya**

[GitHub](https://github.com/aparajaya18-star)