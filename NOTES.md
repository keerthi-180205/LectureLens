# Working notes

Where the project stood on 1 December 2026. Setup and usage are in [README.md](README.md).

## Test course

<https://www.youtube.com/playlist?list=PLE2L2HDWkXHIgq8LDp-KxXuLGyzJS4eft>
(50 lessons, taught in Kannada, automatic Kannada captions only)

19 lessons were imported. YouTube then blocked further caption downloads from the first
laptop. The `data/` folder is not in Git; copy it across or import the playlist again.

## Models

The first laptop (4 GB graphics card, 7 GB memory) used `tutor-gemma3`, a local copy of
Gemma 3 4B weights without a persona. The default, `gemma3:4b`, has **not** been tested with
this project. `llama3.2` and `llama3.1` followed the Kannada captions poorly.

## Open problems, most important first

1. **Memory.** Ollama's model server kept recent prompts in memory (limit 8 GB, about
   390 MB per question), which led to the system killing the model. Setting
   `LLAMA_ARG_CACHE_RAM=0` for the Ollama service disables this. The setting was tested on
   a temporary Ollama server, not on the installed service.
2. **Quizzes.** Questions are often repetitive, and many replies are rejected: the model
   marks complete questions as not usable, or repeats digits until cut off. A quiz can take
   minutes, come out short or fail.
3. **Answers.** In a test of 8 English questions, 4 were answered well. Others missed the
   question or invented Java details. They were not checked against the videos.
4. **Stalled replies.** The app waits 10 minutes before giving up (`core/ollama.py`).
5. **Speed.** About 16 seconds per answer on the first laptop. Showing the video moments
   before the answer, and streaming the answer, would make the wait feel shorter.
6. **Reconnect bug.** The Weak Topics page keeps showing "Cannot reach the server" after the
   server returns, until you switch pages (`frontend/src/pages/WeakTopicsPage.tsx`).
7. **Other subjects.** The quiz instructions in `core/quiz.py` assume a programming course.
8. **Links.** Playlist links without `https://`, or from `music.youtube.com`, are rejected.

## Not tested

- Installing `requirements.txt` into a new Python environment.
- Any course other than the one above.
