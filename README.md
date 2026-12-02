#  StudyHelp AI - RAG Based NCERT Learning Assistant

An AI-powered educational assistant that answers **Class 12 NCERT** questions using **Retrieval-Augmented Generation (RAG)**. Instead of relying solely on a Large Language Model (LLM), StudyHelp AI retrieves relevant textbook content from a vector database and generates accurate, context-aware responses.

---

## Features

- Supports Class 12 Physics, Chemistry, Biology, and Mathematics
-  Retrieval-Augmented Generation (RAG)
-  Semantic Search using Vector Embeddings
-  Subject-wise Vector Databases
-  Multi-turn Conversational AI
-  Fast inference using Groq API
-  Prompt Engineering for improved answer quality
-  Local sign up / sign in with securely hashed passwords
-  Chat history saved separately for every user and every subject
-  Redesigned Streamlit interface with subject cards, source citations and saved activity
-  Two front-ends that share the same data: Streamlit and a vanilla HTML/CSS/JS app
-  ChatGPT-style web UI with light and dark themes, saved per browser
-  Flask backend with cookie-based sessions and JSON endpoints

---

## Project Architecture

```
                User Question
                      │
                      ▼
              Streamlit Interface
                      │
                      ▼
          Hugging Face Embeddings
                      │
                      ▼
          Chroma Vector Database
                      │
          Semantic Similarity Search
                      │
                      ▼
        Relevant NCERT Text Chunks
                      │
                      ▼
        GPT-OSS 120B (Groq API)
                      │
                      ▼
             Context-Aware Answer
```

---

##  Tech Stack

### Programming Language

- Python

### Generative AI

- LangChain
- Retrieval-Augmented Generation (RAG)
- Groq API
- GPT-OSS 120B (configurable with `GROQ_MODEL`)
- Prompt Engineering

### Embeddings

- Hugging Face
- BAAI/bge-base-en-v1.5

### Vector Database

- ChromaDB

### Document Processing

- PyPDFLoader
- RecursiveCharacterTextSplitter

### Frontend

- Streamlit
- HTML / CSS / JavaScript (vanilla, no build step)
- Flask (HTTP API + static file server)

---

##  Project Structure

```
StudyHelp-AI/
│
├── data/
│   ├── bio/
│   ├── chem/
│   ├── maths/
│   └── physics/
│
├── frontend/               # HTML/CSS/JS front-end (no build step)
│   ├── index.html
│   ├── styles.css
│   └── app.js
│
├── src/
│   ├── app.py              # Streamlit UI
│   ├── api.py              # Flask backend + static server for frontend/
│   ├── rag.py              # shared RAG engine (chain, prompt, citations)
│   ├── storage.py          # accounts, sessions and chat history (SQLite)
│   ├── book_vectorized.py
│   └── chatbot_utility.py
│
├── .streamlit/
│   └── config.toml         # Streamlit theme
│
├── storage/                # created on first run (local database)
│   └── studyhelp.db
│
├── run.py                  # python run.py web | streamlit
├── requirements.txt
├── README.md
├── .gitignore
└── screenshots/
```

---

##  Installation

Clone the repository

```bash
git clone https://github.com/yourusername/StudyHelp-AI.git
```

Move into the project directory

```bash
cd StudyHelp-AI
```

Create a virtual environment

```bash
python -m venv venv
```

Activate it

Windows

```bash
venv\Scripts\activate
```

Linux / macOS

```bash
source venv/bin/activate
```

Install dependencies

```bash
pip install -r requirements.txt
```

---

##  Environment Variables

Create a `.env` file.

```env
GROQ_API_KEY=your_api_key
DEVICE=cpu
# Optional - defaults to openai/gpt-oss-120b
GROQ_MODEL=openai/gpt-oss-120b
```

If CUDA is available,

```env
DEVICE=cuda
```

> Groq periodically retires models. If you get a `model_not_found` error, list
> the models available to your key and set `GROQ_MODEL` accordingly:
>
> ```bash
> curl https://api.groq.com/openai/v1/models -H "Authorization: Bearer $GROQ_API_KEY"
> ```

---

##  Generate Vector Database

Run

```bash
python src/book_vectorized.py
```

This will:

- Load all chapter PDFs
- Split documents into semantic chunks
- Generate embeddings
- Store embeddings in ChromaDB

---

##  Run the Application

StudyHelp ships with **two front-ends**. They share the same `storage/studyhelp.db`
and `vector_db/` folders, so accounts and conversations carry over when you
switch between them.

### HTML / CSS / JS front-end (Flask)

```bash
python run.py web
```

Open **http://127.0.0.1:8000**.

### Streamlit front-end

```bash
python run.py streamlit
```

Open **http://localhost:8501**.

You can also start the servers directly:

```bash
python src/api.py
streamlit run src/app.py
```

Both servers can run at the same time. A conversation started in one front-end
appears in the other after a refresh.

> The web front-end loads Markdown, sanitization and math rendering from a CDN
> (marked, DOMPurify and KaTeX). Without internet, answers still display as
> plain text.

The first time you open either app, create an account from the **Create account**
tab. You are signed in immediately and your session is remembered for 30 days.

### Web API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/auth/signup` | Create an account and start a session |
| `POST` | `/api/auth/login` | Sign in |
| `POST` | `/api/auth/logout` | End the current session |
| `GET` | `/api/me` | Current user |
| `GET` | `/api/subjects` | Subjects with chapter/message counts |
| `GET` | `/api/chats/{subject}` | Saved conversation for one subject |
| `GET` | `/api/chats/{subject}/questions` | The student's saved questions for one subject |
| `POST` | `/api/chats/{subject}/messages` | Ask a question and get a cited answer |
| `DELETE` | `/api/chats/{subject}` | Clear the conversation |

---

## 🔐 Accounts & Saved Chats

All account and chat data is stored locally in `storage/studyhelp.db` (SQLite).
Nothing is sent to an external server except the question/context sent to the
Groq API when generating an answer.

- **Passwords** are salted and hashed with PBKDF2-SHA256 (260,000 iterations).
  The plain password is never stored.
- **Chat history** is scoped by `user_id` + `subject`, so every user gets an
  independent conversation for Physics, Chemistry, Biology, Maths, etc.
- **Persistence** - opening a subject reloads its saved conversation from the
  database, even after closing the app or signing in from another day.
- **Clear chat** - the sidebar has a "Clear this chat" action that deletes only
  the current user's conversation for the selected subject.
- **Sign out** - removes the session token from the database and the browser URL.

`storage/` is git-ignored, so your local accounts and chats are not committed.

> **Note:** sessions are kept in the URL (`?session=...`). This is convenient for
> a local study app; if you deploy StudyHelp publicly, use HTTPS and consider
> replacing the query-parameter session with a secure cookie.

---

## 📸 Screenshots


### Subject Selection

![Home](screenshots/home.png)

---

### AI Answer

![Home](screenshots/answer.png)
---

##  Key Features Implemented

- Retrieval-Augmented Generation
- Semantic Search
- Vector Embeddings
- Multi-turn Conversations
- Subject-wise Knowledge Base
- Conversational Memory
- Groq LLM Integration
- Local authentication (sign up / sign in / sign out)
- Per-user, per-subject chat history
- Source citations with chapter and page numbers

---


##  Author

**Sarthak Uniyal**
