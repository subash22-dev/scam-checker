"""
main.py - the web server (FastAPI).

This file only connects web addresses to the code that does the work:
  * /api/check           -> checker.check_message()      (the message checker)
  * /api/lessons, /api/quiz, /api/examples  -> local JSON content
  * /api/dev/run-examples -> built-in examples only (local computer only)
  * everything else      -> the HTML, CSS and JavaScript in the "static" folder

Privacy: the pasted message is read, checked in memory and answered. It is not
saved, not logged and not sent anywhere.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import checker, content

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# The interactive API docs page is switched off to keep the app small and simple.
app = FastAPI(title="Scam Message Checker", docs_url=None, redoc_url=None, openapi_url=None)

# Only the computer running the server may use the developer tools.
LOCAL_ONLY_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}

SECURITY_HEADERS = {
    # Only load scripts, styles and images from this same app. No inline code.
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif request.url.path == "/" or request.url.path.endswith(".html"):
        # Always serve current page markup so navigation edits appear on every page.
        response.headers["Cache-Control"] = "no-store"
    return response


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.post("/api/check")
async def api_check(request: Request):
    # Refuse very large requests before reading them.
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > checker.MAX_BODY_BYTES:
        return error_response(413, "request_too_large", "That request is too large to check.")
    raw_body = await request.body()
    try:
        message = checker.parse_check_request(raw_body)
    except checker.InputProblem as problem:
        return error_response(problem.status, problem.code, problem.message)
    # No logging, saving or counting of "message" happens anywhere.
    return checker.check_message(message)


@app.get("/api/lessons")
def api_lessons():
    return content.lessons()


@app.get("/api/quiz")
def api_quiz():
    return content.quiz()


@app.get("/api/examples")
def api_examples():
    """Safe synthetic examples the Check page can load. Expected results are not included."""
    return {
        "max_length": checker.MAX_MESSAGE_LENGTH,
        "examples": [{"id": e["id"], "title": e["title"], "message": e["message"]} for e in content.examples()],
    }


@app.get("/api/dev/run-examples")
def api_dev_run_examples(request: Request):
    """Run the built-in synthetic examples through the real checker. Never accepts visitor text."""
    host = request.client.host if request.client else ""
    if host not in LOCAL_ONLY_HOSTS:
        return error_response(
            403, "local_only",
            "Developer Tools only work on the computer that runs the server. Open http://localhost:8000 there.",
        )
    runs = []
    for example in content.examples():
        result = checker.check_message(example["message"])
        runs.append({
            "id": example["id"],
            "title": example["title"],
            "message": example["message"],
            "expected_category": example["expected_category"],
            "matches_expected": result["category"] == example["expected_category"],
            "result": result,
        })
    return {"runs": runs}


# Must come last: serves index.html, check.html, css/..., js/... and 404.html.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
