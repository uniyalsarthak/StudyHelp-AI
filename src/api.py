"""StudyHelp Flask backend for the HTML/CSS/JS front-end.

Run it from the project root with either:

    python run.py web
    python src/api.py

It serves ``frontend/`` and the JSON API from the same origin, and shares
``storage/studyhelp.db`` plus the ``vector_db/`` indexes with the Streamlit
app, so accounts and conversations carry over when you switch front-ends.
"""

from __future__ import annotations

import logging
import os
import sys
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory

# Allow ``flask --app src/api.py run`` as well as ``python src/api.py``.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import storage  # noqa: E402
from chatbot_utility import (  # noqa: E402
    get_subject_files,
    get_subjects,
    pretty_subject,
    subject_icon,
)
from rag import (  # noqa: E402
    GROQ_API_KEY,
    MODEL_NAME,
    answer_question,
    history_pairs,
    vector_ready,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("studyhelp.api")

PROJECT_ROOT = os.path.dirname(BASE_DIR)
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")

SESSION_COOKIE = "studyhelp_session"
SESSION_MAX_AGE = 60 * 60 * 24 * storage.SESSION_DAYS

storage.init_db()

app = Flask(__name__, static_folder=None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def error(message: str, status: int):
    return jsonify(detail=message), status


def json_body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def login_required(view):
    """Load the signed-in user into ``g.user`` or answer 401."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        token = request.cookies.get(SESSION_COOKIE)
        user = storage.get_user_by_token(token) if token else None
        if user is None:
            return error("Please sign in to continue.", 401)
        g.user = user
        return view(*args, **kwargs)

    return wrapped


def start_session(payload: dict, user_id: int):
    token = storage.create_session(user_id)
    response = jsonify(payload)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_MAX_AGE,
        httponly=True,
        samesite="Lax",
        path="/",
    )
    return response


def subject_or_404(subject: str):
    if subject not in get_subjects():
        return error("Unknown subject.", 404)
    return None


def subject_payload(subject: str, counts: dict[str, int]) -> dict:
    return {
        "id": subject,
        "name": pretty_subject(subject),
        "icon": subject_icon(subject),
        "chapters": len(get_subject_files(subject)),
        "messages": counts.get(subject, 0),
        "ready": vector_ready(subject),
    }


def clean_text(value, max_length: int) -> str | None:
    """Return stripped text or ``None`` when the value is missing/too long."""
    if value is None:
        return ""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if len(value) > max_length:
        return None
    return value


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@app.post("/api/auth/signup")
def signup():
    data = json_body()

    username = clean_text(data.get("username"), 64)
    if not username:
        return error("Username must be between 1 and 64 characters.", 400)

    password = data.get("password")
    if not isinstance(password, str) or not password or len(password) > 200:
        return error("Password must be between 1 and 200 characters.", 400)

    display_name = data.get("display_name")
    if display_name is not None:
        display_name = clean_text(display_name, 60)
        if display_name is None:
            return error("Name must be at most 60 characters.", 400)
        display_name = display_name or None

    user, failure = storage.create_user(username, password, display_name)
    if failure:
        return error(failure, 400)

    return start_session({"user": user}, user["id"])


@app.post("/api/auth/login")
def login():
    data = json_body()

    username = clean_text(data.get("username"), 64)
    password = data.get("password")
    if not username or not isinstance(password, str) or not password:
        return error("Enter your username and password.", 400)

    user = storage.authenticate(username, password)
    if user is None:
        return error("Incorrect username or password.", 401)

    return start_session({"user": user}, user["id"])


@app.post("/api/auth/logout")
def logout():
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        storage.delete_session(token)

    response = jsonify({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@app.get("/api/me")
@login_required
def me():
    return jsonify({"user": g.user})


# ---------------------------------------------------------------------------
# Subjects and chats
# ---------------------------------------------------------------------------
@app.get("/api/subjects")
@login_required
def list_subjects():
    counts = storage.subject_message_counts(g.user["id"])
    return jsonify(
        {
            "ai_ready": bool(GROQ_API_KEY),
            "subjects": [
                subject_payload(subject, counts) for subject in get_subjects()
            ],
        }
    )


@app.get("/api/chats/<subject>")
@login_required
def get_chat(subject: str):
    missing = subject_or_404(subject)
    if missing:
        return missing

    return jsonify(
        {
            "subject": subject,
            "name": pretty_subject(subject),
            "icon": subject_icon(subject),
            "chapters": len(get_subject_files(subject)),
            "ready": vector_ready(subject),
            "messages": storage.get_messages(g.user["id"], subject),
        }
    )


@app.get("/api/chats/<subject>/questions")
@login_required
def get_questions(subject: str):
    missing = subject_or_404(subject)
    if missing:
        return missing

    return jsonify(
        {"questions": storage.get_questions(g.user["id"], subject)}
    )


@app.post("/api/chats/<subject>/messages")
@login_required
def ask_question(subject: str):
    missing = subject_or_404(subject)
    if missing:
        return missing

    data = json_body()
    question = data.get("question")
    if not isinstance(question, str):
        return error("Question cannot be empty.", 400)
    if len(question) > 4000:
        return error("Question is too long (maximum 4000 characters).", 400)

    question = question.strip()
    if not question:
        return error("Question cannot be empty.", 400)

    if not GROQ_API_KEY:
        return error("GROQ_API_KEY is not configured on the server.", 503)
    if not vector_ready(subject):
        return error(
            "The knowledge base for this subject has not been built yet.", 503
        )

    user_id = g.user["id"]
    history = history_pairs(storage.get_messages(user_id, subject))

    question_id = storage.add_message(user_id, subject, "user", question)
    try:
        answer, sources = answer_question(subject, question, history)
    except Exception:  # noqa: BLE001 - report a clean message to the client
        logger.exception("RAG generation failed for subject %s", subject)
        return error("Could not generate an answer. Please try again.", 502)

    answer_id = storage.add_message(user_id, subject, "assistant", answer, sources)
    return jsonify(
        {
            "question": question,
            "question_id": question_id,
            "answer": answer,
            "answer_id": answer_id,
            "sources": sources,
        }
    )


@app.delete("/api/chats/<subject>")
@login_required
def clear_chat(subject: str):
    missing = subject_or_404(subject)
    if missing:
        return missing

    storage.clear_chat(g.user["id"], subject)
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "model": MODEL_NAME,
            "subjects": get_subjects(),
        }
    )


# ---------------------------------------------------------------------------
# Static front-end
# ---------------------------------------------------------------------------
@app.get("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.get("/<path:filename>")
def frontend_file(filename: str):
    return send_from_directory(FRONTEND_DIR, filename)


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify(detail="Not found."), 404
    return jsonify(detail="Not found."), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    if request.path.startswith("/api/"):
        return jsonify(detail="Method not allowed."), 405
    return jsonify(detail="Method not allowed."), 405


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        debug=os.getenv("FLASK_DEBUG") == "1",
        use_reloader=False,
        threaded=True,
    )
