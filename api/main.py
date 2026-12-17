"""LectureLens server: the API and the web page.  Run:  uvicorn api.main:app"""

import threading

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from core import answer, config, ingest, ollama, progress, quiz, store, youtube

WEB_DIR = config.BASE_DIR / "frontend" / "dist"

app = FastAPI(title="LectureLens")


@app.exception_handler(ollama.OllamaError)
def ollama_unavailable(request: Request, error: ollama.OllamaError):
    return JSONResponse(status_code=503, content={"detail": str(error)})


# ---------------- request bodies ----------------

class ImportRequest(BaseModel):
    url: str = Field(max_length=500)
    limit: int | None = Field(default=None, ge=1)


class AskRequest(BaseModel):
    course_id: str
    question: str = Field(max_length=500)

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The question is empty.")
        return value.strip()


class QuizRequest(BaseModel):
    """A quiz about one whole lesson (video_id) or about a topic across lessons (topic)."""
    course_id: str
    video_id: str | None = None
    topic: str | None = Field(default=None, max_length=100)
    count: int = Field(default=3, ge=1, le=10)

    @model_validator(mode="after")
    def lesson_or_topic(self):
        if bool(self.video_id) == bool(self.topic and self.topic.strip()):
            raise ValueError("Send either video_id or topic.")
        return self


class SubmitRequest(BaseModel):
    answers: list[int | None]


def require_course(course_id: str) -> dict:
    course = store.get_course(course_id)
    if course is None:
        raise HTTPException(404, "Course not found.")
    return course


# ---------------- importing ----------------

# One import at a time. Its progress lives in memory, so restarting the API forgets it
# (the videos already imported are kept, and importing again continues from there).
_import_lock = threading.Lock()
_import_state = {"running": False, "done": 0, "total": 0, "message": "", "error": None}


def _run_import(url: str, limit: int | None):
    def report(done: int, total: int, message: str):
        _import_state.update(done=done, total=total, message=message)

    try:
        ingest.import_course(url, limit, report=report)
    except (youtube.YouTubeError, ollama.OllamaError) as error:
        _import_state["error"] = str(error)
    except Exception as error:
        _import_state["error"] = f"Unexpected error: {type(error).__name__}"
        raise
    finally:
        _import_state["running"] = False
        _import_lock.release()


@app.post("/courses/import", status_code=202)
def start_import(body: ImportRequest, tasks: BackgroundTasks):
    try:
        youtube.playlist_id(body.url)
    except youtube.YouTubeError as error:
        raise HTTPException(400, str(error))
    if not _import_lock.acquire(blocking=False):
        raise HTTPException(409, "Another import is already running.")
    _import_state.update(running=True, done=0, total=0, message="Starting...", error=None)
    tasks.add_task(_run_import, body.url, body.limit)
    return _import_state


@app.get("/courses/import/status")
def import_status():
    return _import_state


# ---------------- using a course ----------------

@app.get("/courses")
def courses():
    return store.list_courses()


@app.post("/ask")
def ask(body: AskRequest):
    require_course(body.course_id)
    return answer.ask(body.course_id, body.question)


@app.post("/quiz")
def create_quiz(body: QuizRequest):
    require_course(body.course_id)
    try:
        return quiz.create(body.course_id, body.video_id, body.count, topic=body.topic)
    except quiz.QuizError as error:
        raise HTTPException(422, str(error))


@app.post("/quiz/{quiz_id}/submit")
def submit_quiz(quiz_id: str, body: SubmitRequest):
    try:
        return quiz.submit(quiz_id, body.answers)
    except quiz.QuizError as error:
        raise HTTPException(400, str(error))


@app.get("/progress/{course_id}")
def course_progress(course_id: str):
    require_course(course_id)
    return progress.report(course_id)


@app.get("/progress/{course_id}/summary")
def course_summary(course_id: str):
    require_course(course_id)
    return progress.summary(course_id)


# ---------------- web page ----------------

# The built interface (npm run build) is served by this same server. This must stay last,
# so that it does not hide the routes above.
if (WEB_DIR / "index.html").is_file():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
else:
    @app.get("/")
    def not_built():
        return {"detail": "The web page is not built yet. In frontend/ run: "
                          "npm install && npm run build, then restart this server."}
