import {
  ChartColumnIncreasing,
  ChevronRight,
  CircleCheckBig,
  Lightbulb,
  Play,
  Trophy,
} from "lucide-react";
import { useEffect, useState } from "react";

import { api, messageOf } from "../api";
import { percent } from "../lib";
import type { Course, Summary } from "../types";
import { ErrorNote } from "./Common";

function Ring({ value }: { value: number | null }) {
  const radius = 52;
  const length = 2 * Math.PI * radius;
  return (
    <div className="ring">
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle cx="60" cy="60" r={radius} className="ring-track" />
        {value !== null && value > 0 && (
          <circle
            cx="60"
            cy="60"
            r={radius}
            className="ring-value"
            strokeDasharray={`${(length * value) / 100} ${length}`}
          />
        )}
      </svg>
      <div>
        <strong>{value === null ? "–" : `${value}%`}</strong>
        <span>Quiz score</span>
      </div>
    </div>
  );
}

interface Props {
  course: Course;
  readyCount: number;
  version: number; // changes after a quiz is submitted
  onWeakTopics: () => void;
}

export default function ProgressPanel({ course, readyCount, version, onWeakTopics }: Props) {
  const [loaded, setLoaded] = useState<{ course: string; summary: Summary } | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    let current = true;
    api.summary(course.id).then(
      (summary) => {
        if (!current) return;
        setLoaded({ course: course.id, summary });
        setProblem("");
      },
      (error) => current && setProblem(messageOf(error)),
    );
    return () => {
      current = false;
    };
  }, [course.id, version]);

  // Never show one course's numbers under another.
  const summary = loaded?.course === course.id ? loaded.summary : null;
  const weak = summary?.weak ?? 0;

  return (
    <aside className="card progress" aria-label="Your progress">
      <h2>
        <ChartColumnIncreasing size={21} className="gold" /> Your Progress
      </h2>
      <ErrorNote message={problem} />
      <div className="progress-body">
        <Ring value={summary ? percent(summary.correct, summary.answered) : null} />
        <dl>
          <div>
            <Play size={17} className="gold" fill="currentColor" />
            <dt>Lessons ready</dt>
            <dd>
              {readyCount} / {course.videos.length}
            </dd>
          </div>
          <div>
            <CircleCheckBig size={17} className="green" />
            <dt>Quizzes taken</dt>
            <dd>{summary?.quizzes ?? "–"}</dd>
          </div>
          <div>
            <Trophy size={17} className="gold" />
            <dt>Weak topics</dt>
            <dd>{summary?.weak ?? "–"}</dd>
          </div>
        </dl>
      </div>
      <button className="focus" onClick={onWeakTopics}>
        <Lightbulb size={22} className="gold" />
        <span>
          <strong>{weak ? "Focus on weak topics" : "Weak topics"}</strong>
          {weak
            ? "Revise the lessons you scored below 70% on."
            : summary?.answered
              ? "Nothing to revise right now. Keep going."
              : "Take a quiz to find out what to revise."}
        </span>
        <ChevronRight size={18} />
      </button>
    </aside>
  );
}
