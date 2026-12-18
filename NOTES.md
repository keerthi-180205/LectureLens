# Working notes

Where the project stood on 18 December 2026. Setup and usage are in [README.md](README.md).
To learn the project for interviews, read [docs/STUDY_GUIDE.md](docs/STUDY_GUIDE.md).

## Courses used for testing

| Course | Captions | Lessons ready |
|---|---|---|
| Java, 50 lessons: <https://www.youtube.com/playlist?list=PLE2L2HDWkXHIgq8LDp-KxXuLGyzJS4eft> | Kannada, automatic | 19 |
| Python ("FUN Python Made Easy", 38 lessons): `PLcTyOFH6d6WIiBKrAJ7yn2d_gqqNH9u8F` | English, automatic | 6 (intro and setup lessons) |
| Python ("Learn python in 1 hour", 15 lessons): `PL41Kod84_sx8eCIphkZLJNe_1bQm7pAZr` | Hindi, automatic | 6 |

- YouTube **blocks caption downloads** after about a dozen to twenty requests from one address
  (it happened three times). The block lasts hours. A blocked attempt on another playlist left an
  empty course in the list. The importer stops at the first block and keeps what it has.
- The `data/` folder (captions, index, outlines, quiz results) is **not in Git**. Back it up
  (`tar czf lecturelens-data.tar.gz data`) and copy it to any other laptop.

## Models and providers

- **Default:** local `gemma3:4b` for text and `bge-m3` for search. Works with the project.
- **Hosted:** `TUTOR_LLM_PROVIDER=gemini`. Save the key once with `python -m core.gemini --save-key`
  (kept in `~/.config/lecturelens/`, never in the project). `python -m core.gemini` lists the
  models a key can use.
- With one free Gemini key, `gemini-3.1-flash-lite` worked (15 requests per minute). `gemini-3.8-flash`,
  `3.5-flash`, `3.6-flash` and `gemma-4-31b-it` hung without replying, `3.7-flash` returned 503,
  `gemini-4-neon` was over quota, and the alias `gemini-pro-latest` was not available.
- The **Claude** provider is written but has only been tested with a fake client (the saved login
  had expired).

## Results so far

| What | Result |
|---|---|
| Search, right lesson first (20 covered questions) | 20/20 hybrid, 17/20 vector, 12/20 keyword |
| Unrelated questions rejected | 4/6 |
| Quiz attempts that passed the checks, Kannada, local Gemma 4B | 12 to 19% at first; 25% after prompt and check fixes; 79% with lesson-wide ideas |
| Same, Gemini 3.1 Flash-Lite | Kannada 97%, English 100%, Hindi 84% |

A pass only means the checks passed. Reading samples by hand still found doubtful answer keys with
every model. Each figure comes from one run on 3 or 4 lessons.

## Open problems, most important first

1. **Wrong or doubtful answer keys.** The model's blind check can agree with its own mistake.
   Ideas: a "report a bad question" button, or checking each key against the captions.
2. **Answer quality is not re-measured** with the hosted model. A small test with the local model
   found 4 of 8 answers good; others missed the question or invented details.
3. **Memory.** Ollama's prompt cache can fill a 7 GB laptop and get the model killed. Setting
   `LLAMA_ARG_CACHE_RAM=0` for the Ollama service fixes it, but it is **not applied** (it needs
   `sudo`). It was tested on a temporary server only.
4. **YouTube blocking.** There is no caption-file import yet, and no slow resumable import.
5. **The first quiz on a lesson is slow** because its outline is built (many model calls). It could
   be built during import.
6. **Small evaluations.** 26 search questions; quizzes were checked on a few lessons per course,
   one run each. The lessons of the English course were mostly setup lessons.
7. **Reconnect bug.** Weak Topics and the progress panel keep an old "Cannot reach the server" until
   you switch pages (`frontend/src/pages/WeakTopicsPage.tsx`).
8. **A topic quiz uses the lesson of the best search result.** If that result is wrong, so is the
   quiz. The page names the lesson so you can notice.
9. **Stalled replies.** The app waits up to 10 minutes for a local model. No streaming, no cancel.
10. **Links.** Playlist links without `https://`, or from `music.youtube.com`, are rejected.

## Not tested

- Installing from `requirements.txt` on a fresh machine.
- The Claude provider with a real account, and the larger Gemini models.
- Courses that are not about programming (the quiz instructions assume programming).
- The React components (only the helper functions have tests).
- A public deployment: there is no sign-in, and the server must stay on your own computer.
