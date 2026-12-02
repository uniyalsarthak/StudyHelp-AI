"""StudyHelp - Streamlit front-end.

Adds local accounts (sign in / sign up) and keeps a separate, persisted chat
history for every user and every subject.
"""

import html
from datetime import datetime

import streamlit as st

import storage
from chatbot_utility import (
    get_subject_files,
    get_subjects,
    pretty_subject,
    subject_icon,
)
from rag import GROQ_API_KEY, answer_question, history_pairs, vector_ready

HOME = "__home__"

SUGGESTIONS = [
    "Explain the most important topics of this subject in simple words.",
    "Give me a 5-mark question with a model answer.",
    "Summarise the chapter I should revise first.",
    "What formulas and definitions should I memorise?",
]

# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="StudyHelp",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

storage.init_db()

CSS = """
<style>
/* ---------- base ---------- */
html, body, [data-testid="stAppViewContainer"] {
    font-family: "Segoe UI", system-ui, -apple-system, "Inter", sans-serif;
}
[data-testid="stAppViewContainer"] { background: #f8fafc; }
header[data-testid="stHeader"] {
    background: rgba(248, 250, 252, 0.82);
    backdrop-filter: blur(8px);
}
#MainMenu, footer { visibility: hidden; }
[data-testid="stAppDeployButton"] { display: none; }
[data-testid="stForm"] { border: none; padding: 0; }
[data-testid="stMainBlockContainer"] {
    max-width: 1120px;
    padding-top: 4rem;
    padding-bottom: 7rem;
}
[data-testid="stSidebarUserContent"] { padding-top: 1rem; }

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #ffffff 0%, #eef2ff 100%);
    border-right: 1px solid rgba(15, 23, 42, 0.06);
}
section[data-testid="stSidebar"] hr {
    margin: 0.9rem 0;
    border-color: rgba(15, 23, 42, 0.08);
}
.brand { display: flex; align-items: center; gap: 0.7rem; margin: 0.2rem 0 0.9rem; }
.brand-badge {
    width: 40px; height: 40px; border-radius: 13px;
    display: grid; place-items: center; font-size: 1.2rem;
    background: linear-gradient(135deg, #6366f1, #22d3ee);
    box-shadow: 0 10px 22px -8px rgba(79, 70, 229, 0.65);
}
.brand-name { font-weight: 800; font-size: 1.05rem; color: #0f172a; line-height: 1.15; }
.brand-sub {
    font-size: 0.66rem; letter-spacing: 0.14em; text-transform: uppercase;
    color: #64748b;
}
.user-chip {
    display: flex; align-items: center; gap: 0.7rem;
    background: #ffffff; border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 15px; padding: 10px 12px;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.user-avatar {
    width: 38px; height: 38px; border-radius: 50%;
    display: grid; place-items: center; color: #ffffff; font-weight: 700;
    background: linear-gradient(135deg, #6366f1, #8b5cf6);
}
.user-name { font-weight: 650; font-size: 0.9rem; color: #0f172a; line-height: 1.2; }
.user-handle { font-size: 0.72rem; color: #64748b; }
.section-label {
    font-size: 0.68rem; font-weight: 700; letter-spacing: 0.12em;
    text-transform: uppercase; color: #64748b; margin: 0.2rem 0 0.4rem;
}
.stat-row {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 0.8rem; color: #334155; padding: 5px 2px;
}
.stat-count {
    font-size: 0.7rem; font-weight: 700; color: #4338ca;
    background: #eef2ff; border-radius: 999px; padding: 2px 8px;
}
section[data-testid="stSidebar"] div[role="radiogroup"] { gap: 0.15rem; }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 7px 9px; border-radius: 10px; width: 100%;
    transition: background 0.15s ease;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background: rgba(99, 102, 241, 0.09);
}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-of-type {
    display: none;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background: #eef2ff;
    box-shadow: inset 0 0 0 1px rgba(99, 102, 241, 0.35);
}

/* ---------- hero / headings ---------- */
.hero {
    position: relative; overflow: hidden;
    background:
        radial-gradient(900px 300px at 15% -20%, rgba(99, 102, 241, 0.30), transparent 65%),
        radial-gradient(700px 260px at 95% 0%, rgba(34, 211, 238, 0.22), transparent 60%),
        #ffffff;
    border: 1px solid rgba(99, 102, 241, 0.18);
    border-radius: 24px;
    padding: 30px 34px;
    margin-bottom: 24px;
    box-shadow: 0 18px 40px -30px rgba(15, 23, 42, 0.35);
}
.hero h1 {
    margin: 6px 0 8px; font-size: 1.9rem; line-height: 1.2; color: #0f172a;
}
.hero p { margin: 0; color: #475569; max-width: 760px; }
.hero-eyebrow {
    font-size: 0.72rem; letter-spacing: 0.16em; font-weight: 700; color: #6366f1;
}
.auth-hero { text-align: center; padding: 8px 0 18px; }
.auth-badge {
    width: 62px; height: 62px; margin: 0 auto 12px; border-radius: 20px;
    display: grid; place-items: center; font-size: 1.9rem;
    background: linear-gradient(135deg, #6366f1, #22d3ee);
    box-shadow: 0 16px 30px -14px rgba(79, 70, 229, 0.8);
}
.auth-hero h1 { margin: 0 0 4px; font-size: 2rem; color: #0f172a; }
.auth-hero p { margin: 0; color: #475569; }

/* ---------- subject cards ---------- */
.subject-card {
    min-height: 118px; display: flex; flex-direction: column; gap: 0.3rem;
    padding-bottom: 0.2rem;
}
.subject-emoji { font-size: 1.8rem; line-height: 1; }
.subject-name { font-weight: 750; font-size: 1.05rem; color: #0f172a; }
.subject-meta { color: #64748b; font-size: 0.78rem; line-height: 1.5; }
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 18px;
    background: #ffffff;
    transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover {
    transform: translateY(-3px);
    border-color: rgba(99, 102, 241, 0.35);
    box-shadow: 0 16px 32px -22px rgba(79, 70, 229, 0.55);
}

/* ---------- buttons ---------- */
.stButton > button, [data-testid="stFormSubmitButton"] > button {
    border-radius: 12px;
    font-weight: 600;
    border: 1px solid rgba(15, 23, 42, 0.12);
    transition: all 0.15s ease;
}
.stButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
    border-color: rgba(99, 102, 241, 0.5);
    color: #4338ca;
    transform: translateY(-1px);
}
.stButton > button[kind="primary"],
[data-testid="stFormSubmitButton"] > button[kind="primary"] {
    background: linear-gradient(135deg, #6366f1, #4f46e5);
    border: none; color: #ffffff;
    box-shadow: 0 10px 22px -12px rgba(79, 70, 229, 0.9);
}

/* ---------- chat ---------- */
.chat-head {
    display: flex; align-items: center; justify-content: space-between;
    gap: 1rem; margin: 2px 0 16px;
}
.chat-title { font-size: 1.35rem; font-weight: 750; color: #0f172a; }
.chat-sub { font-size: 0.8rem; color: #64748b; margin-top: 2px; }
.badge {
    font-size: 0.72rem; font-weight: 600; color: #4338ca; background: #eef2ff;
    border: 1px solid rgba(99, 102, 241, 0.25);
    padding: 5px 11px; border-radius: 999px; white-space: nowrap;
}
[data-testid="stChatMessage"] {
    background: #ffffff;
    border: 1px solid rgba(15, 23, 42, 0.07);
    border-radius: 18px;
    padding: 14px 16px;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background: #eef2ff;
    border-color: rgba(99, 102, 241, 0.22);
}
[data-testid="stChatMessageAvatarUser"] {
    background: linear-gradient(135deg, #6366f1, #8b5cf6) !important;
}
[data-testid="stChatMessageAvatarAssistant"] {
    background: linear-gradient(135deg, #0ea5e9, #22d3ee) !important;
}
[data-testid="stChatMessage"] [data-testid="stExpander"] {
    border: 1px solid rgba(15, 23, 42, 0.07);
    border-radius: 12px;
    background: #f8fafc;
    margin-top: 0.4rem;
}
[data-testid="stChatInput"] {
    border-radius: 16px;
    overflow: hidden;
    border: 1px solid rgba(15, 23, 42, 0.10);
    box-shadow: 0 10px 30px -22px rgba(15, 23, 42, 0.6);
}

/* ---------- empty state ---------- */
.empty-state { text-align: center; padding: 24px 10px 10px; }
.empty-state .emoji { font-size: 2rem; }
.empty-state h3 { margin: 0.35rem 0 0.2rem; color: #0f172a; }
.empty-state p {
    color: #64748b; margin: 0 auto; max-width: 560px; font-size: 0.92rem;
}
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def greeting() -> str:
    hour = datetime.now().hour
    if hour < 5:
        return "Hello"
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def first_name(user: dict) -> str:
    name = (user.get("display_name") or user.get("username") or "there").strip()
    return name.split()[0]


def subject_option_label(option: str) -> str:
    if option == HOME:
        return "🏠  Home"
    return f"{subject_icon(option)}  {pretty_subject(option)}"


def select_subject(subject: str) -> None:
    st.session_state.subject_choice = subject


def queue_prompt(prompt: str) -> None:
    st.session_state.pending_prompt = prompt


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    passage_label = "passage" if len(sources) == 1 else "passages"
    with st.expander(
        f"📖 Sources from your textbook · {len(sources)} {passage_label}"
    ):
        for index, source in enumerate(sources, start=1):
            label = source.get("chapter") or "Textbook"
            if source.get("page"):
                label += f" · page {source['page']}"
            st.markdown(f"**{index}. {label}**")
            if source.get("snippet"):
                st.caption(source["snippet"])


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
def current_user() -> dict | None:
    user = st.session_state.get("user")
    if user:
        return user

    token = st.query_params.get("session")
    if not token:
        return None

    user = storage.get_user_by_token(token)
    if user is None:
        try:
            del st.query_params["session"]
        except KeyError:
            pass
        return None

    st.session_state.user = user
    st.session_state.session_token = token
    return user


def sign_in(user: dict) -> None:
    token = storage.create_session(user["id"])
    st.session_state.user = user
    st.session_state.session_token = token
    st.session_state.pop("subject_choice", None)
    st.session_state.pop("pending_prompt", None)
    st.query_params["session"] = token
    st.rerun()


def sign_out() -> None:
    token = st.session_state.get("session_token")
    if token:
        storage.delete_session(token)
    for key in ("user", "session_token", "subject_choice", "pending_prompt"):
        st.session_state.pop(key, None)
    st.query_params.clear()
    st.rerun()


def render_auth_screen() -> None:
    _, center, _ = st.columns([1, 1.25, 1])
    with center:
        st.markdown(
            """
            <div class="auth-hero">
                <div class="auth-badge">📚</div>
                <h1>StudyHelp</h1>
                <p>Your Class 12 NCERT tutor — grounded in your own textbooks.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            signin_tab, signup_tab = st.tabs(["Sign in", "Create account"])

            with signin_tab:
                with st.form("signin_form"):
                    username = st.text_input(
                        "Username", key="signin_username", placeholder="your username"
                    )
                    password = st.text_input(
                        "Password",
                        type="password",
                        key="signin_password",
                        placeholder="••••••••",
                    )
                    submitted = st.form_submit_button(
                        "Sign in", use_container_width=True, type="primary"
                    )
                if submitted:
                    user = storage.authenticate(username, password)
                    if user is None:
                        st.error("Incorrect username or password.")
                    else:
                        sign_in(user)

            with signup_tab:
                with st.form("signup_form"):
                    display_name = st.text_input(
                        "Your name", key="signup_name", placeholder="Sarthak Uniyal"
                    )
                    new_username = st.text_input(
                        "Username", key="signup_username", placeholder="sarthak"
                    )
                    new_password = st.text_input(
                        "Password",
                        type="password",
                        key="signup_password",
                        placeholder="At least 6 characters",
                    )
                    confirm_password = st.text_input(
                        "Confirm password",
                        type="password",
                        key="signup_confirm",
                        placeholder="Repeat your password",
                    )
                    created = st.form_submit_button(
                        "Create account", use_container_width=True, type="primary"
                    )
                if created:
                    if new_password != confirm_password:
                        st.error("Passwords do not match.")
                    else:
                        user, error = storage.create_user(
                            new_username, new_password, display_name
                        )
                        if error:
                            st.error(error)
                        elif user:
                            sign_in(user)

        st.caption(
            "Your account and chats are stored locally in `storage/studyhelp.db`."
        )


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
def render_sidebar(user: dict, subjects: list[str]) -> str | None:
    options = [HOME] + subjects

    if "subject_choice" not in st.session_state:
        last_subject = storage.last_active_subject(user["id"])
        st.session_state.subject_choice = (
            last_subject if last_subject in subjects else HOME
        )
    if st.session_state.subject_choice not in options:
        st.session_state.subject_choice = HOME

    with st.sidebar:
        st.markdown(
            """
            <div class="brand">
                <div class="brand-badge">📚</div>
                <div>
                    <div class="brand-name">StudyHelp</div>
                    <div class="brand-sub">Class 12 AI Tutor</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        initial = html.escape(first_name(user)[:1].upper())
        st.markdown(
            f"""
            <div class="user-chip">
                <div class="user-avatar">{initial}</div>
                <div>
                    <div class="user-name">{html.escape(user['display_name'])}</div>
                    <div class="user-handle">@{html.escape(user['username'])}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()
        st.markdown(
            '<div class="section-label">Subjects</div>', unsafe_allow_html=True
        )
        choice = st.radio(
            "Subjects",
            options,
            key="subject_choice",
            format_func=subject_option_label,
            label_visibility="collapsed",
        )
        selected = None if choice == HOME else choice

        counts = storage.subject_message_counts(user["id"])
        if counts:
            st.divider()
            st.markdown(
                '<div class="section-label">Saved activity</div>',
                unsafe_allow_html=True,
            )
            for subject, total in sorted(counts.items(), key=lambda item: -item[1]):
                st.markdown(
                    f'<div class="stat-row">'
                    f"<span>{subject_icon(subject)} {html.escape(pretty_subject(subject))}</span>"
                    f'<span class="stat-count">{total}</span>'
                    f"</div>",
                    unsafe_allow_html=True,
                )

        if selected:
            st.divider()
            with st.popover("🧹 Clear this chat", use_container_width=True):
                st.caption(
                    f"This permanently deletes your saved {pretty_subject(selected)} "
                    "conversation."
                )
                if st.button(
                    "Delete chat",
                    key=f"confirm_clear_{selected}",
                    type="primary",
                    use_container_width=True,
                ):
                    storage.clear_chat(user["id"], selected)
                    st.rerun()

        st.divider()
        if st.button("↩  Sign out", use_container_width=True):
            sign_out()

        st.caption("Answers are generated from the PDFs you have indexed.")

    return selected


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def render_home(user: dict, subjects: list[str]) -> None:
    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-eyebrow">CLASS 12 · NCERT · RAG TUTOR</div>
            <h1>{greeting()}, {html.escape(first_name(user))} 👋</h1>
            <p>Pick a subject and ask anything from your textbook. Answers are grounded
            in the chapters you have uploaded, and every conversation is saved to your
            account — separately for each subject.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="section-label">Choose a subject</div>', unsafe_allow_html=True
    )
    st.caption("Each subject keeps its own chat history.")

    counts = storage.subject_message_counts(user["id"])
    per_row = 4
    for start in range(0, len(subjects), per_row):
        row = subjects[start : start + per_row]
        columns = st.columns(per_row, gap="medium")
        for column, subject in zip(columns, row):
            files = get_subject_files(subject)
            saved = counts.get(subject, 0)
            chapter_label = "chapter" if len(files) == 1 else "chapters"
            message_label = "message" if saved == 1 else "messages"
            with column:
                with st.container(border=True):
                    st.markdown(
                        f"""
                        <div class="subject-card">
                            <div class="subject-emoji">{subject_icon(subject)}</div>
                            <div class="subject-name">{html.escape(pretty_subject(subject))}</div>
                            <div class="subject-meta">
                                {len(files)} {chapter_label}<br>
                                {saved} {message_label}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.button(
                        "Open",
                        key=f"open_{subject}",
                        type="primary",
                        use_container_width=True,
                        on_click=select_subject,
                        args=(subject,),
                    )


def render_chat(user: dict, subject: str) -> None:
    name = pretty_subject(subject)
    files = get_subject_files(subject)
    is_ready = vector_ready(subject)
    messages = storage.get_messages(user["id"], subject)
    pending = st.session_state.get("pending_prompt")

    chapter_label = "chapter PDF" if len(files) == 1 else "chapter PDFs"
    message_label = "saved message" if len(messages) == 1 else "saved messages"
    st.markdown(
        f"""
        <div class="chat-head">
            <div>
                <div class="chat-title">{subject_icon(subject)} {html.escape(name)}</div>
                <div class="chat-sub">{len(files)} {chapter_label} indexed · saved to your account</div>
            </div>
            <div class="badge">{len(messages)} {message_label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ready = bool(GROQ_API_KEY) and is_ready
    if not GROQ_API_KEY:
        st.error(
            "`GROQ_API_KEY` is missing. Add it to your `.env` file and restart the app."
        )
    if not is_ready:
        st.warning(
            f"The knowledge base for **{name}** has not been built yet. "
            "Run `python src/book_vectorized.py` to index the PDFs."
        )

    for message in messages:
        role = message["role"]
        with st.chat_message(role):
            st.markdown(message["content"])
            if role == "assistant" and message.get("sources"):
                render_sources(message["sources"])

    if not messages and not pending:
        st.markdown(
            f"""
            <div class="empty-state">
                <div class="emoji">{subject_icon(subject)}</div>
                <h3>No questions yet in {html.escape(name)}</h3>
                <p>Ask a doubt, request a summary, or ask for the most important
                questions. This conversation will be waiting for you next time.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        first, second = st.columns(2, gap="medium")
        for index, suggestion in enumerate(SUGGESTIONS):
            column = first if index % 2 == 0 else second
            with column:
                st.button(
                    suggestion,
                    key=f"suggestion_{index}",
                    use_container_width=True,
                    on_click=queue_prompt,
                    args=(suggestion,),
                    disabled=not ready,
                )

    typed = st.chat_input(
        f"Ask a {name} question…",
        key=f"chat_input_{subject}",
        disabled=not ready,
    )

    if typed:
        prompt = typed
        st.session_state.pop("pending_prompt", None)
    elif pending:
        prompt = pending
        st.session_state.pop("pending_prompt", None)
    else:
        prompt = None

    if prompt:
        handle_prompt(prompt, user, subject, messages)


def handle_prompt(
    prompt: str, user: dict, subject: str, messages: list[dict]
) -> None:
    history = history_pairs(messages)

    storage.add_message(user["id"], subject, "user", prompt)
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching your textbooks…"):
                answer, sources = answer_question(subject, prompt, history)

            st.markdown(answer)
            render_sources(sources)
            storage.add_message(user["id"], subject, "assistant", answer, sources)
        except Exception as exc:  # noqa: BLE001 - surface the failure to the user
            st.error("Something went wrong while generating the answer. Please try again.")
            with st.expander("Error details"):
                st.exception(exc)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main() -> None:
    user = current_user()
    if user is None:
        render_auth_screen()
        return

    subjects = get_subjects()
    selected_subject = render_sidebar(user, subjects)

    if not subjects:
        st.warning(
            "No subjects found. Add PDF folders inside `data/` and run "
            "`python src/book_vectorized.py`."
        )
        return

    if selected_subject is None:
        render_home(user, subjects)
    else:
        render_chat(user, selected_subject)


main()
