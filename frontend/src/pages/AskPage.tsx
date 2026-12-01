import { MessageCircle, SendHorizontal, Zap } from "lucide-react";
import { type FormEvent, type KeyboardEvent, useState } from "react";

import { api, messageOf } from "../api";
import { CardHeading, ErrorNote, Loading, RichText } from "../components/Common";
import Moments from "../components/Moments";
import { exampleQuestions } from "../lib";
import type { Course, Reply, Video } from "../types";

interface Props {
  course: Course;
  lessons: Video[];
  active: boolean;
}

export default function AskPage({ course, lessons, active }: Props) {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<(Reply & { question: string; request: number }) | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const examples = exampleQuestions(lessons);

  async function ask(text: string) {
    const asked = text.trim();
    if (!asked || busy) return;
    setBusy(true);
    setProblem("");
    setReply(null);
    try {
      setReply({ ...(await api.ask(course.id, asked)), question: asked, request: Date.now() });
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setBusy(false);
    }
  }

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void ask(question);
  };

  // Enter sends; Shift+Enter makes a new line.
  const onKey = (event: KeyboardEvent) => {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    void ask(question);
  };

  return (
    <div hidden={!active}>
      <section className="card">
        <CardHeading
          icon={<MessageCircle size={24} />}
          title="Ask a Question"
          subtitle="Get a short answer and jump to the exact moment in the video."
        />
        <form className="ask-box" onSubmit={submit}>
          <textarea
            aria-label="Your question"
            placeholder="Ask anything about this course…"
            rows={3}
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={onKey}
          />
          <button className="send" disabled={busy || !question.trim()} aria-label="Ask">
            <SendHorizontal size={20} />
          </button>
        </form>

        {examples.length > 0 && (
          <div className="examples">
            <h3>
              <Zap size={17} className="gold" fill="currentColor" /> Example questions
            </h3>
            <div>
              {examples.map((example) => (
                <button
                  key={example}
                  className="chip"
                  disabled={busy}
                  onClick={() => {
                    setQuestion(example);
                    void ask(example);
                  }}
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        )}
        {busy && <Loading text="Searching the course… this can take up to a minute." />}
        <ErrorNote message={problem} />
      </section>

      {reply && (
        <section className="card" aria-live="polite">
          <p className="asked">{reply.question}</p>
          {reply.found ? (
            <>
              <div className="answer">
                <RichText text={reply.answer} />
              </div>
              <p className="muted small">
                Written by an AI from lecture captions. Check it against the video.
              </p>
            </>
          ) : (
            <p className="notice">{reply.answer}</p>
          )}
          {reply.moments.length > 0 && (
            <>
              <h3>Watch it explained</h3>
              <Moments key={reply.request} moments={reply.moments} active={active} />
            </>
          )}
        </section>
      )}
    </div>
  );
}
