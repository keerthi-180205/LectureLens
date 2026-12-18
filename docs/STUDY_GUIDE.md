# LectureLens study guide

A guide for understanding this project well enough to explain it end to end in an interview,
and for learning how to read any codebase (for example, before Google Summer of Code).
Last updated 18 December 2026, after the quiz redesign and the hosted-model providers.

Line numbers like `core/search.py:73` point to the start of a function. If a file changes,
search for the function name instead.

## How to use this guide

| Pass | Time | What to do |
|---|---|---|
| 1. Overview | 1 hour | Read Parts 1 and 2. Then draw the architecture from memory |
| 2. Walkthrough | 2 days | Read Parts 3 and 4 with the code open. Run the trace tool (below) |
| 3. Drill | 2 days | Part 6 (stories), Part 7 (questions). Answer each one out loud, without reading |
| 4. Transfer | 2 days | Part 8 (reading any codebase) and Part 9 (Google Summer of Code) |

**Best way to learn:** explain each flow out loud as if teaching a friend. Where you get stuck,
open the code. This is called teach-back, and it works better than re-reading.

**See inside the search:** this prints every step for one question.

```bash
python -m evaluation.trace "What is the difference between while and do while?"
```

---

# Part 1. The story

## The problem
Long video courses are hard to search. A student remembers that "something about
do-while loops" was explained, but not in which video, or where.

## The solution in one sentence
LectureLens turns a YouTube course playlist into a tutor: ask a question, get a short answer,
and watch the video from the exact moment it is explained. Then take a quiz, and see which
lessons you should revise.

## Your 60-second pitch
> LectureLens is a tutor for YouTube courses that runs on my own computer. You paste a playlist,
> and it downloads the captions, splits them into 50-second pieces and indexes them with
> embeddings in a vector database. When you ask a question, it combines semantic search and
> keyword search, gives the best passages to a language model, and shows a short answer with
> links to the exact video moments. It also writes quizzes, either about a whole lesson or about
> one topic, and tracks which lessons you are weak in. The model that writes the text is a
> setting: a small local model by default, or a hosted one. On my 20 test questions that the course
> covers, English questions found the right lesson first 20 times out of 20 on a Kannada course. I measured
> quiz quality too: with a small local model about 79% of attempts gave a question that passed
> my checks, and with a hosted model 84 to 100% on three courses. I read samples by hand, and
> some answer keys were still doubtful, so I treat the numbers as evidence, not proof.

## What you built, and what you used

| You built | You used (existing tools) |
|---|---|
| The import pipeline and chunking | `yt-dlp`, `youtube-transcript-api` |
| Hybrid search (merging two rankings) | ChromaDB (vector search), `bge-m3` (embeddings) |
| Prompts, answers, lesson outlines and quizzes | Gemma 3 4B through Ollama; optionally Gemini or Claude through an API |
| The provider switch, rate-limit handling, key storage | `google-genai`, `anthropic` (optional packages) |
| The API, progress tracking, web page | FastAPI, SQLite, React |
| The evaluation, the quiz test script and tests | `pytest`, Node's test runner |

Be clear about this in interviews. "I built a RAG application using these tools" is honest and
strong. "I built a language model" is not true.

## Numbers worth remembering

| Fact | Value |
|---|---|
| Main test course | 50 lessons, Kannada, automatic captions. 19 imported (about 5.5 hours, 488 chunks) |
| Other courses tried | 6 lessons of an English Python course, 6 of a Hindi Python course (both automatic captions) |
| Chunk size | 50 seconds, with 10 seconds of overlap (not tuned) |
| Search | 30 candidates from each method, best 5 kept, at most 3 per lesson |
| "Not in the course" cutoff | similarity below 0.45 |
| Correct lesson ranked first | 20/20 hybrid, 17/20 vector only, 12/20 keyword only |
| Correct moment in top 5 | 4/5 labelled moments |
| Unrelated questions rejected | 4/6 |
| Quiz attempts that passed the checks, Kannada course, local Gemma 4B | 12 to 19% at first, 25% after prompt fixes, **79%** with lesson-wide ideas |
| Same, hosted Gemini 3.1 Flash-Lite | Kannada **97%** (29/30), English **100%** (36/36), Hindi **84%** (21/25) |
| Repeat detection | questions that mean the same score 0.81 to 0.91 (cosine); different ones 0.78 or less. Threshold 0.8 |
| API endpoints | 8 |
| Tests | 129 Python, 6 frontend |
| Speed | about 16 seconds per answer with the local model on a 4 GB GPU laptop; 3 to 15 seconds per quiz attempt with Gemini on the free plan |

**Always say what a pass rate means:** the question passed my checks (valid format, no reference to
unseen things, and the model answered its own question the same way). It does not mean the
question is good or correct. I read samples by hand and found doubtful keys in all models.

---

# Part 2. Architecture

```
 Browser (React page)
        |  HTTP + JSON
        v
 FastAPI server  (api/main.py)  ---- also serves the built web page
        |
        v
 core/  (the logic)
   youtube.py  -> YouTube (playlist list, captions)
   chunking.py -> cuts captions into 50-second pieces
   ingest.py   -> runs the import steps
   search.py   -> vector + keyword search, merged
   answer.py   -> question -> prompt -> model -> answer + moments
   outline.py  -> the ideas each lesson teaches (kept on disk)
   quiz.py     -> writes and marks quizzes (by lesson or by topic)
   progress.py -> quiz results, weak topics
   llm.py      -> picks who writes text: ollama.py, gemini.py or claude.py
   ollama.py   -> local models (bge-m3 always; Gemma 3 by default)
   store.py    -> saves courses and chunks
        |
        +--> Ollama     bge-m3 (embeddings), Gemma 3 4B (text, default)
        +--> Gemini / Claude APIs (optional: text only)
        +--> ChromaDB   data/chroma/         the searchable chunks
        +--> JSON files data/courses/        playlists and lesson status
        +--> JSON files data/transcripts/    downloaded captions (a cache)
        +--> JSON files data/outlines/       ideas per lesson, one file per model
        +--> SQLite     data/progress.db     quizzes and answers
```

## Folder map

| Folder | Job |
|---|---|
| `core/` | All the logic. No web code in here |
| `api/` | Thin web layer: checks input, calls `core/`, returns JSON |
| `frontend/` | The React page (TypeScript, built with Vite) |
| `evaluation/` | Measures search quality, and the trace tool |
| `tests/` | Automated tests with the models replaced by fakes |
| `data/` | Created on your computer, never committed |

**Why keep logic out of the web layer?** `core/` can be tested without a server, and used from a
command line (`python -m core.ingest`) as well as the web page. This is a common pattern worth
naming in interviews: "separation of concerns".

## Flow 1: importing a playlist

1. `import_course` (`core/ingest.py:26`) starts. It first checks the embedding model works, so
   it fails early instead of after a long download.
2. `list_playlist` (`core/youtube.py:48`) validates the playlist ID, runs `yt-dlp` and gets
   every video's ID and title.
3. The course is saved as JSON, each lesson marked `pending`.
4. For each lesson, `index_video` (`core/ingest.py:13`) does:
   1. `fetch_transcript` (`core/youtube.py:91`): download captions, choose the best track,
      and cache them in `data/transcripts/`. If YouTube blocks the request, the import stops.
   2. `make_chunks` (`core/chunking.py:6`): group caption lines into 50-second windows that
      overlap by 10 seconds.
   3. `ollama.embed` (`core/ollama.py:49`): turn each chunk (title plus text) into a list of
      1,024 numbers.
   4. `save_chunks` (`core/store.py:34`): store text, numbers and details (lesson, start time)
      in ChromaDB.
5. It waits 10 seconds between downloads, and saves progress after every lesson. If it stops,
   running it again continues where it left off.

## Flow 2: asking a question

1. The page sends `POST /ask` with the course and question (`api/main.py:115`). The server
   checks the question is 1 to 500 characters.
2. `answer.ask` (`core/answer.py:42`) calls `search.search` (`core/search.py:73`):
   1. Embed the question.
   2. Vector search: the 30 closest chunks. **If even the closest is below 0.45, stop.** The
      course does not cover it, so the language model is never called.
   3. Keyword search (BM25): the 30 chunks that share the most words.
   4. Merge the two rankings (reciprocal rank fusion).
   5. Keep the best 5, but at most 3 per lesson and no overlapping moments.
3. `build_prompt` (`core/answer.py:34`) puts the 5 passages and the question into a prompt.
4. `llm.generate` (`core/llm.py:28`) asks the chosen model for a short English answer. By
   default that is Gemma 3 through Ollama (`core/ollama.py:60`).
5. If the reply contains `NOT_FOUND`, the page shows "closest moments" instead of an answer.
6. The page shows the answer and the moments. Clicking one opens a YouTube player at that second.

## Flow 3: a quiz and the progress panel

A quiz is about **one whole lesson**, or about **one topic** (the page has "By lesson" and
"By topic"). Questions are no longer written from a single 50-second moment: that gave generic
and repeated questions. Instead the quiz works on the **ideas a lesson teaches**.

1. `POST /quiz` takes `video_id` **or** `topic` (exactly one) and calls `quiz.create`
   (`core/quiz.py:231`).
2. **Lesson quiz:** `sources_for` (`core/quiz.py:180`) loads the lesson's chunks and asks
   `outline.get` (`core/outline.py:102`) for its ideas.
   - A lesson is far longer than the model can read at once (about 21,000 characters of Kannada
     captions). So `outline.build` (`:67`) reads it in groups of 3 chunks (about 2 minutes),
     asks the model to list up to 3 ideas each, and drops ideas that repeat an earlier one.
   - The list is saved in `data/outlines/`, one file per model, so it is built only once.
   - Ideas you missed in an earlier quiz come first, then a spread across the lesson.
3. **Topic quiz:** `sources_for_topic` (`:197`) searches the course for the topic, takes the
   lesson of the **best result** (a lesson covers one topic), and ranks that lesson's ideas by
   how close they are to the topic. If the course does not cover it, you get "not covered".
4. For each idea, `write_question` (`:163`) gives the model the lesson's captions for that
   stretch plus a line `TEST THIS IDEA: ...`, and then:
   1. the model returns a question in a fixed JSON shape;
   2. `parse_question` (`:111`) checks it: four different options, a valid answer, and `flaw`
      (`:100`) rejects questions that refer to things the student cannot see ("the code
      snippet", "the lesson") and explanations that mention option numbers;
   3. the options are shuffled (small models like to put the answer first);
   4. `answer_agrees` (`:66`) asks the model to answer its own question without the key. If the
      answers differ, the question is dropped.
5. `create` also drops a question whose meaning repeats one already chosen: it compares embeddings
   and rejects a cosine similarity of 0.8 or more (`SAME_QUESTION`).
6. The quiz is saved in SQLite with the answers. The page gets the questions **without** answers.
7. `POST /quiz/{id}/submit` marks it, saves each answer, and returns the score, explanations and
   a **review link per question**: the whole lesson from the start, with the idea in words.
8. The progress panel counts the **latest** answer for each idea. A lesson below 70% is "weak".

If no ideas can be found (for example the model returns nothing), the quiz falls back to the old
single-moment method, so a quiz never fails only because of the outline.

---

# Part 3. The ideas you must understand

For each idea: what it is, where it is in the code, and a question to practise.

## 1. Tokens and the context window
A language model reads **tokens**: pieces of words. English averages about 4 characters per
token. Kannada needs many more: between 0.8 and 1.7 tokens per character in our tests,
depending on the model.
The **context window** is how many tokens the model can read at once. Ollama quietly cuts
off anything longer, so we set it explicitly (`NUM_CTX = 8192`, `core/config.py`).
*Practise:* Why did we set the context window by hand?

## 2. Embeddings
An embedding turns text into a list of numbers (1,024 for `bge-m3`) so that **similar meanings
give similar numbers**. "What is a loop?" and a caption explaining loops end up close together,
even in different languages. `bge-m3` is trained on many languages, which is why English
questions can find Kannada captions.
*Practise:* Why can an English question find Kannada text?

## 3. Similarity and vector databases
To compare two embeddings we use **cosine similarity**: how much the two lists of numbers point
the same way (1 = same direction, 0 = unrelated). A vector database (ChromaDB) stores the
numbers and finds the closest ones quickly using an index (HNSW), instead of comparing against
every chunk. See `nearest_chunks` (`core/store.py:68`); `similarity = 1 - distance`.
*Practise:* Why not compare the question with every chunk yourself?
*Honest answer:* At 488 chunks you could. The database matters at larger sizes.

## 4. Chunking
Models and search work best on pieces of the right size. Too short loses context; too long
mixes topics. We use 50 seconds with 10 seconds of overlap so an explanation that crosses a
boundary is still whole in one chunk (`core/chunking.py:6`).
*Practise:* What happens if chunks are 5 seconds long? 5 minutes long?

## 5. Keyword search (BM25)
BM25 scores a chunk higher when it contains the query's rare words many times (but with
diminishing returns, and shorter chunks favoured). We wrote it ourselves (`core/search.py:28`)
in about 20 lines. Good for exact names like `HashMap`; useless when question and captions
use different languages.
*Practise:* When does keyword search beat vector search? When does it fail?

## 6. Hybrid search and reciprocal rank fusion
Two rankings are merged with `score = sum of 1 / (60 + rank)` (`core/search.py:49`).
A chunk ranked 1st by vector and 9th by keyword scores 1/61 + 1/69 = 0.0309. Using ranks, not
raw scores, matters because the two methods' scores are on different scales.
Our test: hybrid got the right lesson first 20/20 times, vector alone 17/20, keywords alone 12/20.
*Practise:* Why use ranks and not the scores?

## 6b. A weakness the trace tool reveals
`pick_diverse` (`core/search.py:58`) allows at most 3 chunks per lesson. For "difference between
while and do while", that forces lessons 19 and 12 into the final five, which are not about
loops. They add noise to the prompt. This is a real trade-off: variety against relevance.
*Practise:* How would you fix this? (Idea: only apply the limit when the scores are close.)

## 7. The "not in the course" cutoff
If the closest chunk is below 0.45 similarity, we skip the model. In our tests covered questions
scored 0.47 to 0.71 and unrelated ones 0.34 to 0.50, so the ranges **overlap**. A single
cutoff cannot be perfect (4 of 6 unrelated questions were rejected).
*Practise:* How would you choose the cutoff better? (More test questions; a re-ranker.)

## 8. Prompting and grounding (RAG)
RAG means: **retrieve** relevant text, then ask the model to **generate** an answer using only
that text. The instructions are in `SYSTEM` (`core/answer.py:9`): answer in English, at most 150
words, use only the excerpts, say `NOT_FOUND` if the topic is not discussed. Grounding reduces,
but does not remove, made-up details.
*Practise:* What is a hallucination? Show one from this project.
*Example:* For type casting, the model said the `double` keyword converts values. That is not
how Java casting works, and the captions did not say it.

## 9. Structured output
For quizzes we need machine-readable output, so we pass a **JSON schema**
(`SCHEMA`, `core/quiz.py:35`) and Ollama forces the reply into that shape. We still validate it
(`parse_question`), because valid JSON is not the same as a good question.
*Practise:* Why validate if the schema already forces the shape?

## 10. Checking a model with a model
`answer_agrees` asks the model to take its own quiz with the key hidden. If it disagrees, the
question is dropped. It catches some bad keys. It is **not proof**: the same model can make the
same mistake twice.

## 11. Running models locally
Ollama runs open models on your own machine. Gemma 3 4B is about 4 billion parameters, shrunk
to roughly 3.3 GB ("quantized"). A 4 GB GPU cannot hold all of it plus working memory, so about
a third runs on the slower CPU. That is why answers take about 16 seconds.
A hosted model (Gemini or Claude) removes the memory problem and is much more accurate, but
lecture text and questions leave your machine, calls cost money, and there are rate limits.
*Practise:* What are the trade-offs of local against a hosted model? What did we measure?

## 12. Evaluation
Search quality is measured with `evaluation/run.py`: for each question, did the right lesson come
first (top-1), in the top 5, and what is the average of 1/rank (MRR)? Limits to state honestly:
only 26 questions; lesson titles are part of the searched text (an advantage); the moment labels
were written from captions, not by watching the videos; and it measures search, not whether the
written answers are correct.
*Practise:* What would you add to make the evaluation convincing?

## 13. Splitting a long text to fit the context window (map and reduce)
A whole lesson is too long for the model's window. So the outline reads it in groups (map: each
group gives a few ideas) and merges the results (reduce: remove repeats). The same idea is used
for summarizing long documents.
*Practise:* Why not paste the whole lesson in? (It does not fit, and long inputs make small models
miss details.)

## 14. Measuring repeats by meaning
Two questions can be the same in other words. Exact text matching misses that. We embed each
question and compare with cosine similarity. We **measured** where to cut: repeats scored 0.81 to
0.91, different questions 0.78 or less, so the cutoff is 0.8. Inside one narrow topic everything
looks similar (0.75 to 0.85), so the same method cannot separate ideas; it works for questions.
*Practise:* Why is a cutoff chosen from data better than a guess?

## 15. A provider switch
`llm.generate` (`core/llm.py:28`) sends the request to Ollama, Gemini or Claude depending on
`TUTOR_LLM_PROVIDER`. The rest of the app never knows which. Each provider turns its own errors
into the same two exceptions, `OllamaError` (cannot be used) and `BadReply` (this one reply
failed). This is the "adapter" pattern.
*Practise:* What is the benefit? (Change the model with no other code change, and compare them.)

## 16. Rate limits and keys
Free hosted plans allow few requests per minute (15 for the model we used). `gemini.generate`
(`core/gemini.py:146`) reads how long Google says to wait, waits, and tries again, but does
not wait for a daily limit. It also sets a request timeout, because some busy models simply never
answered. The API key is read from an environment variable or a private file (`KEY_FILE`,
`core/gemini.py:19`) that only you can read; it is never in the project.
*Practise:* Why is a key never put in the code or in Git?

## 17. Why the quiz needs an honest evaluation
A "pass rate" only says the checks passed. The model's blind check can agree with its own wrong
key. So we also read samples by hand, and use blind grading sheets (the grader does not know which
model wrote a question). One early sheet was flawed: repeats across versions made the grader mark
"repeated" for reasons that had nothing to do with quality. Measuring is itself something to get
right.
*Practise:* What is a confounder, and which one did we hit?

---

# Part 4. Code tour

Read in this order. For each file, ask: what goes in, what comes out, what can fail?

## `core/config.py`
All settings in one place, each overridable by an environment variable. A reader can see every
tunable number here. Good practice to point out.

## `core/youtube.py`
- `playlist_id` (`:32`) extracts and **validates** the ID with a regular expression.
- `list_playlist` (`:48`) runs `yt-dlp` as a subprocess. The command is built from the validated
  ID, so user input never reaches the command line directly (this prevents command injection).
- `fetch_transcript` (`:91`) caches to disk and writes to a temporary file then renames it, so a
  crash never leaves half a file.
- Failure mode: YouTube blocks the unofficial caption library after about 20 requests.

## `core/chunking.py`
`make_chunks` (`:6`) is the one tricky algorithm: windows by **start time**, with the next window
starting 10 seconds before the last one ended. Read its tests in
`tests/test_chunking_and_youtube.py`.

## `core/ollama.py`
A small client with readable errors. `_post` (`:20`) retries once if the model process was
killed (low memory), and turns Ollama's "token repeat limit" error into `BadReply`, so callers
can skip that one reply. `generate` (`:60`) always sets a maximum reply length.
Failure mode: a 600 second timeout means a stalled model makes the page wait 10 minutes.

## `core/store.py`
Two kinds of storage: ChromaDB for chunks, and JSON files for courses. `get_course` (`:93`)
rejects any course ID that is not letters, digits, `_` or `-` because the ID becomes part of a
file path (this prevents path traversal).

## `core/search.py`
Read it slowly; it is the heart of the project. `search` (`:73`) calls `tokenize`, `bm25_rank`,
`merge_rankings` and `pick_diverse`. The `_SEPARATORS` expression splits on punctuation rather
than using `\w+`, because Python's `\w` breaks Kannada words (their vowel signs are not
"word" characters).

## `core/answer.py`
Short: build a prompt, call the model, look for `NOT_FOUND`. Note that it returns the moments
even when the model gives an answer, so the student can verify it.

## `core/quiz.py`
The most defensive file. Read it in this order: `parse_question` and `flaw` (what a valid question
is), `write_question` (one checked question), `sources_for` and `sources_for_topic` (what to write
questions from), then `create` (the loop, with repeat removal) and `submit`. Failure modes: the
model's own `usable` flag used to reject most chunks (see Part 6), and wrong answer keys still get
through, because the blind check can agree with a wrong key.

## `core/outline.py`
`build` (`:67`) turns a lesson into a list of ideas; `get` (`:102`) keeps it on disk (one file per
model, with a version number so old ones are rebuilt). `similar` and `cosine` measure repeats.
Note the fallback: no ideas means the quiz uses single moments.

## `core/llm.py`, `core/ollama.py`, `core/gemini.py`, `core/claude.py`
`llm.py` is 30 lines: choose the provider, forward the call. `gemini.py` shows what a real
hosted client needs: a key from the environment or a private file, a timeout, waiting out
per-minute limits (`_rate_limit_wait`, `:94`), readable errors (`_explain`, `:119`), a schema
without limits the API does not take (`_simplify`, `:77`), and `python -m core.gemini` to list the
models a key can use. `claude.py` is the same idea for Claude and is only tested with a fake client.

## `core/progress.py`
SQLite. `record_results` (`:56`) marks a quiz submitted and saves the answers in **one
transaction**, and refuses a second submission. A manual check with 12 simultaneous submits let
exactly one through. (That check is not in the automated tests.)
`_latest` (`:74`) uses `MAX(id) ... GROUP BY` to take the newest answer per **idea** (older
quizzes were tracked by moment, so the table has both and an upgrade step adds the new column).

## `api/main.py`
Thin on purpose. Pydantic models validate input (for example, a question must be 1 to 500
characters). One global lock allows only one import at a time; its progress is kept in memory.
The last lines serve the built React page, which **must come last** so it does not hide the
API routes (`:155`).

## `frontend/`
Know these ideas, not every line:
- **State** (`useState`) holds the courses, the current page, answers and quizzes.
- **Effects** (`useEffect`) fetch data and poll the server every 10 seconds (every 2 during an
  import).
- **Props** pass data down; `key={course.id}` resets a page when the course changes.
- All three pages stay mounted and are hidden with CSS, so an answer survives switching tabs.
  The video is removed when leaving a page so it stops playing.
- `src/api.ts` is the only file that calls the server, and turns failures into readable messages.
- Text from the model is rendered as **text, never HTML**, so a malicious caption cannot inject
  a script (`src/components/Common.tsx`).
- Vite builds the page into `frontend/dist/`, which FastAPI serves. During development Vite's
  server forwards API calls to FastAPI.

## `tests/`
| File | What it protects |
|---|---|
| `conftest.py` | Fake embeddings, a temporary data folder, a small test course |
| `test_chunking_and_youtube.py` | Chunk edge cases, playlist link validation |
| `test_search_and_ingest.py` | Search, "not covered", resumable and blocked imports |
| `test_quiz_and_api.py` | Quiz rules, stuck replies, scoring, input validation, errors |
| `test_outline.py` | Ideas per lesson, caching, topic quizzes, repeats by meaning, progress by idea |
| `test_gemini.py`, `test_claude.py` | Request shape, errors, rate-limit waiting, key file, provider switch (fake clients) |
| `test_evaluation.py`, `test_trace.py`, `test_quiz_baseline.py` | The measuring tools |

The tests run offline because the models and YouTube are replaced by fakes. Be ready to say what
the tests do **not** cover: real model quality, and the React components.

---

# Part 5. Design decisions

| Decision | Alternative | Why we chose it | Cost |
|---|---|---|---|
| Use YouTube captions | Transcribe audio with Whisper | Fast, no GPU, no downloads | Unofficial library, can be blocked; no captions means no lesson |
| Embed title + text | Text only | Titles are clean topic labels, helping noisy captions | Makes the evaluation easier than reality |
| 50 s chunks, 10 s overlap | Other sizes | Enough context, precise video moment | Not tuned; chosen by judgement |
| Hybrid search | Vector only | Measured better (20/20 vs 17/20) | More code, keyword part needs a full scan per query |
| Local models (Ollama) | Hosted API | Private, free, works offline | Slow and memory-hungry on a small laptop |
| Gemma 3 4B | Llama 3.2/3.1 | Followed Kannada captions far better in a test | Still makes mistakes |
| ChromaDB | Plain files or FAISS | Easy, stores text and details too | Extra dependency |
| SQLite for progress | A server database | One user, no setup | Not for many users |
| Self-written BM25 | A library | Small, and needed custom tokenising for Kannada | We must maintain it |
| React + FastAPI | One framework | Clear separation, modern, matches the mockup | Two build systems |
| Second "check" call in quizzes | None | Filters some wrong keys | Slower; not proof |
| Quiz from a lesson's ideas | One 50-second moment per question | Questions cover the lesson and repeat less | An outline costs many model calls the first time |
| Repeats removed by embedding similarity (0.8) | Exact text match | Catches reworded repeats; cutoff measured | Costs one embedding per question |
| A provider switch (`llm.py`) | One fixed model | Compare models; hosted is far more accurate | Privacy, cost and rate limits with hosted models |
| Key in a private file, not the code | Environment variable only | Works in every terminal tab, never committed | Plain text in your home folder |
| Topic quiz uses one lesson | Mix lessons | In this course one video is one topic | A wrong best search result picks the wrong lesson |

---

# Part 6. What went wrong, and what it taught us

Use these as "tell me about a problem you solved" answers. **Only tell a story if you can explain
the technical details.** Practise each in four parts: situation, what I tried, what I found,
what I changed.

1. **The old code assumed Hindi, but the course is Kannada.** The first version transcribed with
   `language="hi"`. Lesson: check your assumptions about the data before tuning anything.
2. **Small models could not read Kannada captions.** `llama3.2` gave generic summaries; Gemma 3
   followed the text. Lesson: compare models on your own data, not on reputation.
3. **YouTube blocked caption downloads after about 19 videos.** We slowed the pace from 2 to
   10 seconds, cached every download, and made imports resumable. Lesson: design for failure,
   and respect rate limits.
4. **A model personality leaked into answers.** A community model carried a character persona in
   built-in messages, so answers sounded like a game character. We created a clean local copy of
   the same weights. Lesson: inspect what a model comes with.
5. **Runaway generation.** One quiz request ran 453 seconds because the model never stopped. We
   capped reply lengths (350 tokens for questions, 40 for the check). Lesson: always put limits
   on anything that can loop.
6. **"Token repeat limit reached" cancelled whole quizzes.** One stuck reply lost the good
   questions. We skip the bad reply and keep the rest. Lesson: handle partial failure.
7. **Memory exhaustion.** The model server kept a copy of each prompt in memory (about 390 MB per
   question, 8 GB limit), filling a 7 GB laptop, until the system killed the model and a request
   hung for 10 minutes. We found it in the server logs and confirmed a configuration setting on
   a temporary server. Lesson: logs and measurements beat guessing. (The fix still needs to be
   applied on the real service.)
8. **A model flag that could not be trusted.** Quiz questions had a `usable` field, but the model
   often marked complete questions as not usable, so many replies were thrown away. Lesson:
   measure how often each filter rejects, then question the filter.
9. **Only 12% of quiz attempts gave a usable question.** I wrote a test script and then a second
   script that recorded why each attempt failed: 22 of 32 were refused by that flag. Reading the
   four that passed, all had problems: three referred to "the lesson" or "the code snippet", and
   one explanation said "option 2" after the options had been shuffled. Fixes: a prompt that says
   the student cannot see the screen, two checks in code, and examples in the prompt. Lesson:
   find the cause before reaching for a bigger tool such as fine-tuning.
10. **One 50-second chunk per question gave generic, repeated questions.** A grader marked many
    as repeats, and asked for quizzes about the whole video. I built lesson outlines: read the
    lesson in groups, list the ideas, remove repeats, then write one question per idea. Pass rate
    on the same lessons went from 25% (three runs) to 79% (one run) with the same small model. Lesson: change the
    design when the data says the design is the problem.
11. **My first comparison sheet was unfair.** I put 20 questions from only 4 lessons in front of
    the grader, so repeats were certain whichever model wrote them. I rebuilt it to show only what
    a real quiz would keep. Lesson: check your measuring method before trusting its result.
12. **Getting a hosted model to work took five separate fixes.** A saved login had expired; the
    environment variable existed in one terminal tab only and held a placeholder; the model name I
    chose was not available; several large models hung or were over quota; and the free plan
    allowed 15 requests per minute. Fixes: a private key file, `python -m core.gemini` to list
    usable models, a request timeout, and waiting out per-minute limits. Lesson: failure handling
    is most of the work in a real integration.
13. **YouTube blocked captions again.** After about a dozen downloads in 15 minutes, from a home
    address. Cached captions kept everything already fetched. For demos, use imported data and
    never depend on a live import.

---

# Part 7. Interview questions

Answer each out loud first. Short model answers follow.

## The project
**1. Explain the project in a minute.** Use the pitch in Part 1.

**2. What was the hardest part?** Making quiz generation reliable. Only 12% of attempts worked
at first. I found out why (a refusal flag, questions about unseen code, a wrong option number),
fixed those, then redesigned the quiz around the ideas of a whole lesson, which took the pass
rate to 79% with the same small model, and 84 to 100% with a hosted one.

**3. What would you do differently?** Build a bigger evaluation set first, including questions
the course does not cover, and measure answer quality, not only search and quizzes. Stream
answers. Import captions from files, so a YouTube block cannot stop an import.

## RAG and search
**4. What is RAG and why use it?** Retrieve relevant text and give it to the model, so answers
come from your data instead of the model's memory. It reduces made-up answers and lets you point
to sources.

**5. What is an embedding?** A list of numbers for a piece of text, built so similar meanings
are close together.

**6. Why hybrid search?** Vector search understands meaning and works across languages; keyword
search is exact. Merging them gave the right lesson first 20/20, against 17/20 and 12/20.

**7. Explain reciprocal rank fusion.** Each result scores `1/(60+rank)` in each list, and scores
are added. It uses ranks, so the two methods' different score scales do not matter.

**8. How did you choose the chunk size?** Judgement: long enough for context, short enough to
jump to one moment. It is not tuned, and I would test other sizes with the evaluation set.

**9. How do you handle a question the course does not cover?** If the best vector similarity is
below 0.45 we skip the model. If the model says `NOT_FOUND`, we show the closest moments.
Limitation: the score ranges for covered and unrelated questions overlap.

**10. How do you reduce hallucination?** Instructions to use only the excerpts, `NOT_FOUND`,
showing the source moments, and a note that the answer is AI-written. It is reduced, not removed.

**11. How would you evaluate answer quality?** A bigger labelled set; check answers against the
source text (faithfulness); and human review of a sample. I measured search and quizzes, but not
yet the written answers with the hosted model.

**12. Why is the evaluation weak?** 26 questions, titles help matching, labels came from
captions, and it does not test answers or quizzes.

**13. How would you scale it to 100,000 chunks?** Keyword search currently reads every chunk
per question, so cache a BM25 index. Use ChromaDB's filters, and consider a re-ranker.

## Models and performance
**14. Why local models?** Free, private, offline. The cost is speed and memory.

**15. Why is it slow?** The 4B model does not fit entirely on a 4 GB GPU, so part runs on the CPU
at about 14 tokens per second; plus reading about 2,000 tokens of passages first.

**16. What is quantization?** Storing model numbers with fewer bits (here about 4) so the model
fits in less memory, at a small cost in quality.

**17. Would fine-tuning help?** Not first. The quiz pass rate rose from 12% to 79% by fixing the
prompt, the checks and the design, and to about 97% by changing the model, all with no training.
I would fine-tune only for what is still wrong, with a held-out set of lessons. Search is already
good, so fine-tuning would not help there.

## Backend
**18. Why FastAPI?** Fast to write, automatic input validation with Pydantic, and automatic
documentation at `/docs`.

**19. How do you stop two imports running at once?** A lock. The second request gets HTTP 409.

**20. How do you prevent a quiz being submitted twice?** One SQL statement,
`UPDATE ... WHERE submitted = 0`; only one caller changes a row. I checked this by hand with
12 simultaneous submits; it is not in the automated tests.

**21. Security considerations?** Input is validated; IDs are checked before use in file paths;
`yt-dlp` gets a command built from a validated ID; model text is shown as text. Gaps: no sign-in
(single user, local), and the server must not be exposed to a network.

**22. How do you handle errors from the model?** Readable messages, one retry if the model
process was killed, skipping one bad reply in quizzes, and a 503 status when the model is
unavailable.

## Frontend
**23. Why React?** Components and state make a multi-page interface manageable, and it suits
the polling and loading states we need.

**24. How does the page keep state when you switch tabs?** All pages stay mounted and are hidden.

**25. How do you avoid showing one course's results under another?** `key={course.id}` remounts
the pages when the course changes.

**26. How is cross-site scripting prevented?** React escapes text, and we never insert model
output as HTML.

## Testing and quality
**27. How did you test with a model that gives different answers each time?** Replace the model
and YouTube with fakes so tests are fast and repeatable. Test the real models separately with
the evaluation script and manual runs.

**28. What is not tested?** Real answer quality, the React components, and a fresh install on
another machine.

**29. How do you know it works?** 129 Python and 6 frontend tests, a retrieval evaluation, a quiz
test script I ran on three courses and two kinds of model, hand-reading of samples, and manual
runs of every feature. The known weaknesses are written down in `NOTES.md`.

## About how you worked
**30. Did you use AI to write it?** Answer honestly (see below).

## Quizzes, models and providers
**31. How do you stop a quiz repeating itself?** Ideas are listed once per lesson, and each new
question is compared by embedding with the ones already chosen. I measured that reworded repeats
score 0.81 to 0.91 and different questions 0.78 or less, so the cutoff is 0.8.

**32. Why did you add a provider switch?** The local 4B model was the bottleneck for quality. With a
switch I could run the same test on a local and a hosted model and compare. The rest of the code
calls one function, and each provider maps its errors to the same two exceptions.

**33. How do you handle API rate limits?** Google's error says how long to wait, so the client waits
that long and retries up to six times. It does not wait for a daily limit, and it sets a request
timeout because some busy models never answered.

**34. How do you keep an API key safe?** It is read from the environment or a private file in my
home folder (permissions 600), never from the code or Git. A command saves it with a hidden prompt,
and the tests check that it is never printed.

**35. How do you know the quiz is better?** Pass rates on the same lessons: 12 to 19%, then 25%, then
79%, then 97% with a hosted model. But a pass only means the checks passed, so I also read samples.
I found doubtful keys in every model, so I would not call it solved.

**36. Did the language of the captions matter?** For search, yes: English captions let keyword
search match real words, where Kannada captions only matched the English titles. For quiz quality
it mattered less: doubtful keys appeared with English captions too, and lesson type mattered more
(concept lessons gave good questions; installation lessons gave vague ones). One run per course, so
this is an early sign, not proof.

**37. What if YouTube blocks the import during a demo?** Never import live. Use data already on disk,
copy the `data/` folder to the demo machine, and have a screen recording. Explain that the app
stops at the first block and keeps what it has, and that a real product would use caption files
or the official API for videos you own.

## A note on honesty
This project was built with an AI coding assistant. In an interview, the best answer is a direct
one: *"I used an AI assistant for much of the code, and then I studied it, tested it and can
explain every part."* That is credible only if it is true. This guide exists to make it true.
Never claim work you cannot explain, and never claim results you did not measure.

---

# Part 8. How to read any codebase

This routine works on any project. Practise it first on LectureLens, then on a small open-source
project, then on your Google Summer of Code organization's code.

## The 8 steps

1. **Use it before you read it.** Install it, run it, click through every feature. You cannot
   understand code for something you have not seen working.
2. **Read the README and the docs.** What is it for? How do you run it? How do you contribute?
   Open `CONTRIBUTING.md` if there is one.
3. **Look at the shape.** List the folders and the size of each file. Find the **entry points**
   (where the program starts) and the **data stores**.
   ```bash
   git ls-files | head -80
   wc -l $(git ls-files '*.py') | sort -n | tail
   ```
4. **Read the tests.** Tests show what the authors think the code must do, with examples.
   Run them, and read the names:
   ```bash
   pytest -v
   ```
5. **Trace one request end to end.** Pick one action (for us, "ask a question") and follow it
   from the first function to the last. Use search to jump between files, and print statements
   or a debugger to watch real values.
   ```bash
   grep -rn "def ask" core api
   python -m evaluation.trace "your question"
   ```
6. **Read the history.** Why was this written? `git log` and `git blame` answer that. Issues and
   pull requests answer why decisions were made.
   ```bash
   git log --oneline | head -20
   git log -p -- core/search.py
   ```
7. **Draw it.** On paper, draw the boxes and arrows from memory. Where you cannot, you do not
   understand it yet.
8. **Change something small.** Rename a message, change a constant, add a test, fix a typo. The
   fastest way to learn a codebase is to change it and see what breaks.

## Habits that make you faster
- **Start from outputs, work backwards.** Find where a message on screen comes from:
  `grep -rn "covered in this course" core`
- **Read signatures and docstrings first**, bodies second.
- **Do not read everything.** Aim to understand the main path, then the parts you need.
- **Keep notes** in your own words: what each file does, and your open questions.
- **Learn the project's rules:** formatter, linter, commit style, test command. Follow them.

## Practice exercises on this project
Do these without help, in this order. Write what you expected before you run anything.

1. Change `CHUNK_SECONDS` from 50 to 30. Predict what changes in the trace output, then check
   Use a copy of your data so the real index is untouched. Edit `CHUNK_SECONDS` in
   `core/config.py`, then re-index three lessons:
   `TUTOR_DATA_DIR=/path/to/copy python -m core.ingest "<playlist link>" --limit 3 --reindex`.
2. Find where the sentence "That does not seem to be covered in this course." is produced and
   under which condition.
3. Add a new setting (for example, `TOP_K` read from an environment variable) and a test for it.
4. Make `pick_diverse` apply its 3-per-lesson limit only when scores are close. Use the trace
   tool to show the before and after.
5. Add a `/health` endpoint with a test.
6. Fix a known problem from `NOTES.md`, for example: Weak Topics keeps an old error after the
   server comes back. Write the test first.
7. Add another provider to `core/llm.py` (follow `core/gemini.py`), with tests that use a fake
   client.

---

# Part 9. Google Summer of Code (GSoC): decisions

## What is confirmed (checked 17 December 2026)
Sources: the [announcement](https://opensource.googleblog.com/2026/12/collaborate-code-create-gsoc-2027-is-here.html),
the [timeline](https://developers.google.com/open-source/gsoc/timeline) and the
[program page](https://summerofcode.withgoogle.com/programs/2027).
- **Organizations apply 18 January to 2 February 2027** (announcement). The program page lists
  17 February as the organization deadline. Accepted organizations are told around 18 February.
- **Contributor proposals:** the timeline page and flyer say 15 to 30 March 2027; the program page
  says proposals open on 30 March. Google's pages disagree, so check the official page again.
- Accepted projects are announced on 29 April; coding starts 24 May; standard projects end around
  23 August.
- **The 2027 list of organizations is not public until about 18 February.** Start with
  organizations that took part in earlier years.
- **AI rules differ by organization.** Google's
  [guidance](https://developers.google.com/open-source/gsoc/resources/ai_guidance) says some
  organizations forbid AI in proposals, and others forbid AI-generated code. Follow each
  organization's policy and take full responsibility for everything you submit.

## What this means for you
1. **Your own understanding is the product.** Mentors choose people who can read their code,
   ask good questions and finish work.
2. **Write your own proposal and your own contributions.** Use AI to learn and explain, if the
   organization allows it. Do not paste generated code or text into a proposal or pull request.
3. **This project is evidence, not the application.** Organizations care most about what you do in
   **their** codebase. Say honestly that AI helped build this project.

## How to choose organizations (the process)
Skills used for the filter: Python, ML, FastAPI, LLMs, agents, RAG; no JavaScript, TypeScript or
React. Google publishes the organization data, and I filtered it (183 organizations in 2026):
**22 remain** (`docs/GSOC_SHORTLIST.md` has the list, years and links).
1. **Pool:** organizations that used Python and show AI or ML signals, and list no front-end
   language. Prefer ones that took part in many of the last 5 years (20 of the broader 47 took part
   in all 5).
2. **Read the ideas pages** (each organization links one) and mark every idea: Yes, Could learn, No.
   Keep an organization only if at least **two ideas** are Yes.
3. **30-minute check:** contributor guide, recently merged pull requests from newcomers, how fast
   maintainers answer, the setup working on your machine, and the AI policy.
4. **Score and narrow:** work on **3** now, apply to **1 or 2** later. Keep 3 backups, and decide on
   19 February, the day after the list appears.
First three to read: Project Mesa (agents), DeepChem (LLM ideas), ML4SCI (machine learning, long
history). Backups: MoFA Org, HumanAI, JdeRobot, MetaBrainz, CERN-HSF.

## A plan from today
| When | Goal | Output |
|---|---|---|
| Now to 17 January | Read ideas pages, run the 30-minute check, set up 3 projects, learn the pull request workflow (fork, branch, commit, push, review) | A scorecard and 3 working setups |
| Until 18 February | First small pull requests (docs, tests, small bugs) to the 3 | 1 or 2 merged, public questions asked |
| 18 February | The 2027 list appears. Drop organizations that were not accepted, switch to backups | 1 or 2 chosen |
| Late February to March | Read their new ideas, talk to mentors, write your own proposal, get feedback early | A reviewed proposal |
| Contributor period (dates to confirm) | Submit 1 or 2 proposals | Submitted |

## What a proposal needs
1. **Problem:** what is wrong or missing, in their words.
2. **Plan:** the approach, with the files and parts of their code you will change.
3. **Timeline:** week by week, with realistic scope and time for review.
4. **You:** why you can do it, with links to your **merged pull requests** in their repository.
5. **Risks:** what may go wrong and how you will handle it.

## Habits mentors notice
- You ask specific questions after trying ("I tried X, got Y, expected Z").
- Your pull requests are small, tested and follow their style.
- You respond to review quickly and politely.
- You say when you are stuck, early.

---

# Checklist: can you do these without notes?

- [ ] Draw the architecture and the three flows
- [ ] Explain embeddings, cosine similarity, BM25 and reciprocal rank fusion
- [ ] Say why 50 seconds, 0.45, and top 5, and admit they are not tuned
- [ ] Describe two failures and how they were fixed
- [ ] List the limitations honestly
- [ ] Run the trace tool and explain every step
- [ ] Explain how the quiz works: outline, one question per idea, checks, repeats by meaning
- [ ] Say what the quiz pass rate does and does not mean, and quote the numbers
- [ ] Explain the provider switch, and what went wrong when adding a hosted model
- [ ] Complete practice exercises 1 to 3 in Part 8
- [ ] Explain how you would read a codebase you have never seen
- [ ] Say what you will do before GSoC proposals open
