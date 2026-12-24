"""Static links only. The browser handles sign-in and submission."""
from urllib.parse import urlencode

VERSION = "0.5.0"
REPO = "https://github.com/sit241/perekladka"


def issue_url(kind):
    template = {"bug": "bug.yml", "question": "question.yml"}[kind]
    query = urlencode({"template": template, "version": VERSION})
    return f"{REPO}/issues/new?{query}"
