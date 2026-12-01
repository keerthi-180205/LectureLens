import { Check, CircleCheckBig, X } from "lucide-react";
import { type FormEvent, useState } from "react";

import { api, messageOf } from "../api";
import { CardHeading, ErrorNote, Loading } from "../components/Common";
import Moments from "../components/Moments";
import type { Course, Marked, Quiz, Video } from "../types";

interface Props {
  course: Course;
  lessons: Video[];
  active: boolean;
  onSubmitted: () => void;
}

export default function QuizPage({ course, lessons, active, onSubmitted }: Props) {
  const [lesson, setLesson] = useState("");
  const [count, setCount] = useState(3);
  const [quiz, setQuiz] = useState<(Quiz & { requested: number }) | null>(null);
  const [chosen, setChosen] = useState<Record<number, number>>({});
  const [marked, setMarked] = useState<Marked | null>(null);
  const [busy, setBusy] = useState<"" | "writing" | "checking">("");
  const [problem, setProblem] = useState("");
  const lessonId = lesson || lessons[0].id;
  const answered = Object.keys(chosen).length;

  async function create() {
    setBusy("writing");
    setProblem("");
    setQuiz(null);
    setMarked(null);
    setChosen({});
    try {
      setQuiz({ ...(await api.createQuiz(course.id, lessonId, count)), requested: count });
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setBusy("");
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!quiz || answered < quiz.questions.length) return;
    setBusy("checking");
    setProblem("");
    try {
      setMarked(await api.submitQuiz(quiz.id, quiz.questions.map((_, i) => chosen[i])));
      onSubmitted();
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setBusy("");
    }
  }

  return (
    <div hidden={!active}>
      <section className="card">
        <CardHeading
          icon={<CircleCheckBig size={24} />}
          title="Take a Quiz"
          subtitle="Questions are written from the lesson you choose."
        />
        <div className="quiz-setup">
          <label>
            Lesson
            <select value={lessonId} onChange={(e) => setLesson(e.target.value)}>
              {lessons.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.number}. {v.title}
                </option>
              ))}
            </select>
          </label>
          <label>
            Questions
            <select value={count} onChange={(e) => setCount(Number(e.target.value))}>
              {[1, 2, 3, 4, 5].map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
          <button className="button primary" onClick={create} disabled={busy !== ""}>
            Create quiz
          </button>
        </div>
        {busy === "writing" && <Loading text="Writing questions… this can take a minute or two." />}
        <ErrorNote message={problem} />
      </section>

      {quiz && !marked && (
        <form className="card" onSubmit={submit}>
          {quiz.questions.length < quiz.requested && (
            <p className="notice short-quiz">
              Only {quiz.questions.length} of {quiz.requested} questions could be written this
              time.
            </p>
          )}
          {quiz.questions.map((q, n) => (
            <fieldset key={n}>
              <legend>
                {n + 1}. {q.question}
              </legend>
              {q.options.map((option, i) => (
                <label key={i} className={chosen[n] === i ? "option selected" : "option"}>
                  <input
                    type="radio"
                    name={`${quiz.id}-${n}`}
                    checked={chosen[n] === i}
                    onChange={() => setChosen({ ...chosen, [n]: i })}
                  />
                  {option}
                </label>
              ))}
            </fieldset>
          ))}
          <div className="submit-row">
            <button
              className="button primary"
              disabled={busy !== "" || answered < quiz.questions.length}
            >
              {busy === "checking" ? "Checking…" : "Check answers"}
            </button>
            <span className="muted">
              {answered} of {quiz.questions.length} answered
            </span>
          </div>
        </form>
      )}

      {quiz && marked && (
        <section className="card" aria-live="polite">
          <h2 className="score">
            Score: {marked.score} / {marked.total}
          </h2>
          {marked.results.map((result, n) => (
            <article key={n} className={result.correct ? "result right" : "result wrong"}>
              <span className="result-icon" aria-label={result.correct ? "Correct" : "Wrong"}>
                {result.correct ? <Check size={16} /> : <X size={16} />}
              </span>
              <div>
                <h3>{result.question}</h3>
                {!result.correct && (
                  <p className="muted">Your answer: {quiz.questions[n].options[chosen[n]]}</p>
                )}
                <p>
                  <strong>Correct answer:</strong> {result.right_answer}
                </p>
                <p className="muted">{result.explanation}</p>
              </div>
            </article>
          ))}
          <p className="muted small">
            Questions are written by an AI. If one looks wrong, check the video.
          </p>
          <h3>Watch the explanations</h3>
          <Moments key={quiz.id} moments={marked.results.map((r) => r.moment)} active={active} />
        </section>
      )}
    </div>
  );
}
