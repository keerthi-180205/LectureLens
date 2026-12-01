import { ChartColumnIncreasing } from "lucide-react";
import { useEffect, useState } from "react";

import { api, messageOf } from "../api";
import { CardHeading, ErrorNote, Loading } from "../components/Common";
import Moments from "../components/Moments";
import { percent } from "../lib";
import type { Course, LessonReport } from "../types";

interface Props {
  course: Course;
  active: boolean;
  version: number; // changes after a quiz is submitted
  onTakeQuiz: () => void;
}

export default function WeakTopicsPage({ course, active, version, onTakeQuiz }: Props) {
  const [report, setReport] = useState<LessonReport[] | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    if (!active) return;
    let current = true;
    api.report(course.id).then(
      (lessons) => {
        if (!current) return;
        setReport(lessons);
        setProblem("");
      },
      (error) => current && setProblem(messageOf(error)),
    );
    return () => {
      current = false;
    };
  }, [course.id, active, version]);

  return (
    <div hidden={!active}>
      <section className="card">
        <CardHeading
          icon={<ChartColumnIncreasing size={24} />}
          title="Weak Topics"
          subtitle="Your quiz results by lesson, weakest first."
        />
        <ErrorNote message={problem} />
        {report === null && !problem && <Loading text="Loading your results…" />}
        {report?.length === 0 && (
          <div className="empty">
            <p>Take a quiz and your weak topics will appear here.</p>
            <button className="button primary" onClick={onTakeQuiz}>
              Take a quiz
            </button>
          </div>
        )}
      </section>

      {report?.map((lesson) => (
        <section key={lesson.video_id} className="card">
          <div className="lesson-head">
            <h3>
              Lesson {lesson.video_number} · {lesson.video_title}
            </h3>
            <span className={lesson.weak ? "tag weak" : "tag"}>
              {lesson.weak ? "Needs revision" : "Good"}
            </span>
          </div>
          <div className="bar" aria-hidden="true">
            <span
              className={lesson.weak ? "weak" : ""}
              style={{ width: `${percent(lesson.correct, lesson.answered) ?? 0}%` }}
            />
          </div>
          <p className="muted">
            {lesson.correct} of {lesson.answered} correct
          </p>
          {lesson.revise.length > 0 && <Moments moments={lesson.revise} active={active} />}
        </section>
      ))}
    </div>
  );
}
