# LectureLens

**A tutor for any YouTube course playlist.**

Paste a YouTube playlist, ask a question, and watch the video from the moment it is explained.
Then take a quiz, and see which lessons to revise.

Everything except YouTube itself (captions and video playback) runs on your own computer,
using [Ollama](https://ollama.com) models.

## What it does

- **Ask:** a short English answer, plus buttons that play the matching moments
- **Quiz:** multiple-choice questions about a whole lesson, or about one topic across the
  course, each linked back to the lesson that teaches the idea
- **Weak topics:** lessons you score below 70% on, with the moments to watch again

## How it works

```
Playlist link -> captions -> 50-second overlapping chunks -> bge-m3 embeddings -> ChromaDB

Question -> meaning search + keyword search -> merged ranking -> gemma3:4b writes the answer
Lesson   -> chosen chunks -> gemma3:4b writes questions -> results saved in SQLite

Browser (React) -> FastAPI server, which also serves the built web page
```

If even the closest chunk is not similar enough to the question, the tutor says the course
does not cover it and the language model is not called. Each quiz question is answered a
second time without the key, and dropped if the two answers differ.

## Setup

You need Python 3.10 or newer, [Node.js](https://nodejs.org) 22.18 or newer, and
[Ollama](https://ollama.com/download).

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
ollama pull bge-m3
```

```bash
ollama pull gemma3:4b
```

Build the web page (repeat this after changing anything in `frontend/`):

```bash
npm --prefix frontend install
```

```bash
npm --prefix frontend run build
```

## Usage

Start the server:

```bash
uvicorn api.main:app
```

Open <http://127.0.0.1:8000>, choose **Import playlist**, and paste a playlist link. Start
with a few lessons to check that it works.

If port 8000 is already in use, pick another one and open that address instead:

```bash
uvicorn api.main:app --port 8010
```

You can also import from the command line. Lessons already imported are skipped:

```bash
python -m core.ingest "https://www.youtube.com/playlist?list=YOUR_PLAYLIST_ID" --limit 3
```

## Working on the web page

For live reloading, keep the server running on port 8010 and start the development server
in a second terminal. It prints the address to open:

```bash
npm --prefix frontend run dev
```

If the server uses another port, set `API_URL`, for example
`API_URL=http://127.0.0.1:8000`.

## Settings

Set any of these as environment variables. All are defined in [core/config.py](core/config.py).

| Variable | Default | Meaning |
|---|---|---|
| `TUTOR_LLM_PROVIDER` | `ollama` | Who writes answers, lesson outlines and quizzes: `ollama` (local), `gemini` or `claude` (hosted) |
| `TUTOR_ANSWER_MODEL` | `gemma3:4b` | Ollama model used when the provider is `ollama` |
| `TUTOR_GEMINI_MODEL` | `gemini-pro-latest` | Gemini model used when the provider is `gemini` (name an exact model to pin it) |
| `TUTOR_CLAUDE_MODEL` | `claude-opus-5-5` | Claude model used when the provider is `claude` |
| `TUTOR_CLAUDE_EFFORT` | `medium` | How hard Claude thinks: `low`, `medium`, `high`, `xhigh` or `max` |
| `TUTOR_CLAUDE_FALLBACKS` | `1` | `0` stops the API retrying a declined request on a fallback model |
| `TUTOR_EMBED_MODEL` | `bge-m3` | Ollama embedding model (re-import after changing it) |
| `TUTOR_MIN_SIMILARITY` | `0.45` | Higher rejects more questions as "not in the course" |
| `TUTOR_NUM_CTX` | `8192` | Context window of the answer model |
| `TUTOR_FETCH_DELAY` | `10` | Seconds between caption downloads |
| `TUTOR_DATA_DIR` | `data/` | Where captions, the index and quiz results are kept |
| `OLLAMA_URL` | `http://localhost:11434` | Where Ollama is running |

To change the chunk length, edit `CHUNK_SECONDS` and run the import with `--reindex`.

### Using a hosted model instead of the local one (optional)

Search always uses the local embedding model. Only the step that writes answers, lesson
outlines and quizzes can move to a hosted model. Lesson captions and questions are then sent to
the provider, and calls may cost money, so check the provider's data terms for your plan first.
Keep the key in your terminal: never put it in the code or in a file that is committed.

Gemini:

```bash
pip install google-genai
```

Save the key once. It asks for it with a hidden prompt and keeps it in a private file in your
home folder (`~/.config/lecturelens/gemini_key`, readable only by you), then checks that it works
and lists the models you can use. You can also set `GEMINI_API_KEY` in your terminal instead.

```bash
python -m core.gemini --save-key
```

```bash
TUTOR_LLM_PROVIDER=gemini TUTOR_GEMINI_MODEL=<a model from the list> uvicorn api.main:app
```

Claude works the same way with `pip install anthropic`, a login (`ant auth login`) or
`ANTHROPIC_API_KEY`, and `TUTOR_LLM_PROVIDER=claude`.

## API

| Method and path | Body | Result |
|---|---|---|
| `POST /courses/import` | `{"url", "limit"?}` | Starts an import |
| `GET /courses/import/status` | | Import progress |
| `GET /courses` | | Imported courses and lessons |
| `POST /ask` | `{"course_id", "question"}` | `{"found", "answer", "moments"}` |
| `POST /quiz` | `{"course_id", "video_id" or "topic", "count"?}` | Questions without answers |
| `POST /quiz/{id}/submit` | `{"answers": [0, 2, 1]}` | Score and explanations |
| `GET /progress/{course_id}` | | Scores per lesson, weakest first |
| `GET /progress/{course_id}/summary` | | Quizzes taken, answers right, weak lessons |

Interactive documentation is at `/docs` on the server.

## Testing

The Python tests run offline, with the language models and YouTube replaced by stand-ins:

```bash
pip install -r requirements-dev.txt
```

```bash
pytest
```

Type-check the web page and test its helper functions:

```bash
npm --prefix frontend run typecheck
```

```bash
npm --prefix frontend test
```

## Measuring search quality

[evaluation/questions.json](evaluation/questions.json) holds questions about one Java course,
each with the lesson that answers it. After importing that course:

```bash
python -m evaluation.run
```

Result on the first 19 lessons of a 50-lesson Java course taught in Kannada, with English
questions (20 covered by the course, 6 unrelated):

| Search | Right lesson first | Right lesson in top 5 | Labelled moment in top 5 | Unrelated rejected |
|---|---|---|---|---|
| Meaning only | 17/20 | 20/20 | 5/5 | 4/6 |
| Keywords only | 12/20 | 15/20 | 0/5 | not measured |
| Combined (used by the app) | 20/20 | 20/20 | 4/5 | 4/6 |

Read these with care. The set is small. Lesson titles are in English and are part of the
searched text, which makes finding the right lesson easier. The moments were labelled from
captions without checking the video. The table measures search only, not whether the written
answers or quiz questions are correct.

## Project structure

```
core/
  config.py     settings
  youtube.py    playlist listing and caption download
  chunking.py   captions to timed chunks
  ollama.py     calls to the local models
  gemini.py     calls to the hosted Gemini model (optional)
  claude.py     calls to the hosted Claude model (optional)
  llm.py        picks the local or a hosted model for writing text
  store.py      ChromaDB and course files
  ingest.py     the import steps
  search.py     meaning + keyword search
  answer.py     question answering
  outline.py    the ideas each lesson teaches (kept on disk, used by quizzes)
  quiz.py       quiz writing and marking
  progress.py   quiz results and weak topics
api/main.py     FastAPI server
frontend/       React + TypeScript web page, built with Vite
  src/App.tsx       layout and shared state
  src/pages/        Ask, Quiz and Weak Topics
  src/components/   sidebar, video moments, progress panel, import dialog
  src/api.ts        calls to the server
evaluation/     search quality measurement
tests/          Python tests
data/           created on your computer; never committed
```

## Limitations

- Videos without captions are skipped. Transcribing them is not built yet.
- Captions are downloaded with an unofficial library. YouTube may block it, especially from
  cloud servers, and changes on YouTube's side can break it. Read YouTube's terms of service
  before offering this to other people.
- Quiz instructions assume a programming course.
- Questions the model gets stuck on or writes badly are skipped, so a quiz can take a few
  minutes and still contain fewer questions than requested.
- Answers and quiz questions are written by a small local model and can be wrong,
  particularly when captions are automatic or not in English.
- The models need a few gigabytes of free memory. If Ollama reports that the model stopped
  unexpectedly, close other programs or choose a smaller model.
- One student per installation, and no sign-in. Keep the server on your own computer.
