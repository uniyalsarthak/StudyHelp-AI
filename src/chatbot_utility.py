import os

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

DATA_DIR = os.path.join(PROJECT_ROOT, "data")

SUBJECT_NAMES = {
    "physics": "Physics",
    "chem": "Chemistry",
    "chemistry": "Chemistry",
    "bio": "Biology",
    "biology": "Biology",
    "maths": "Maths",
    "math": "Mathematics",
    "mathematics": "Mathematics",
}


# Get available subjects
def get_subjects():
    if not os.path.isdir(DATA_DIR):
        return []

    subjects = [
        folder for folder in os.listdir(DATA_DIR)
        if os.path.isdir(os.path.join(DATA_DIR, folder))
    ]
    return sorted(subjects)


# Get PDFs inside a subject
def get_subject_files(subject):
    subject_path = os.path.join(DATA_DIR, subject)

    if not os.path.exists(subject_path):
        return []

    files = [
        file_name for file_name in os.listdir(subject_path)
        if file_name.lower().endswith(".pdf")
    ]
    return sorted(files)


# Presentation helpers shared by both front-ends
def pretty_subject(subject):
    key = subject.strip().lower()
    if key in SUBJECT_NAMES:
        return SUBJECT_NAMES[key]
    return subject.replace("_", " ").replace("-", " ").title()


def subject_icon(subject):
    key = subject.lower()
    if "phy" in key:
        return "⚛️"
    if "chem" in key:
        return "🧪"
    if "bio" in key:
        return "🧬"
    if "math" in key:
        return "📐"
    return "📘"
