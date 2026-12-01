import {
  ChartColumnIncreasing,
  CircleCheckBig,
  Lightbulb,
  ListPlus,
  MessageCircle,
} from "lucide-react";

import type { Course, ImportStatus, Page } from "../types";
import { PlayMark, Waves, Wordmark } from "./Logo";

const LINKS = [
  { page: "ask", label: "Ask", Icon: MessageCircle },
  { page: "quiz", label: "Quiz", Icon: CircleCheckBig },
  { page: "weak", label: "Weak Topics", Icon: ChartColumnIncreasing },
] as const;

interface Props {
  courses: Course[];
  course: Course | null;
  readyCount: number;
  page: Page;
  importStatus: ImportStatus | null;
  onPage: (page: Page) => void;
  onCourse: (id: string) => void;
  onImport: () => void;
}

export default function Sidebar(props: Props) {
  const { courses, course, readyCount, page, importStatus } = props;
  return (
    <aside className="sidebar">
      <div className="brand">
        <PlayMark />
        <span>
          <Wordmark />
        </span>
      </div>
      <p className="tagline">Your AI tutor for YouTube courses</p>

      <div className="sidebar-course">
        {course && (
          <>
            <label htmlFor="course">Course</label>
            <select id="course" value={course.id} onChange={(e) => props.onCourse(e.target.value)}>
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.title}
                </option>
              ))}
            </select>
            <p className="ready">
              <span className={readyCount ? "dot" : "dot grey"} />
              {readyCount} of {course.videos.length} lessons ready
            </p>
          </>
        )}
        <button className="button ghost" onClick={props.onImport}>
          <ListPlus size={17} />
          {importStatus?.running
            ? `Importing ${importStatus.done}/${importStatus.total || "…"}`
            : "Import playlist"}
        </button>
      </div>

      <nav aria-label="Main">
        {LINKS.map(({ page: target, label, Icon }) => (
          <button
            key={target}
            className={page === target ? "navlink active" : "navlink"}
            aria-current={page === target ? "page" : undefined}
            onClick={() => props.onPage(target)}
          >
            <Icon size={20} />
            {label}
          </button>
        ))}
      </nav>

      <div className="howto">
        <Lightbulb size={22} className="gold" />
        <div>
          <h3>How it works</h3>
          <p>Ask questions, take quizzes, and see which lessons to revise.</p>
        </div>
      </div>
      <Waves className="sidebar-waves" />
    </aside>
  );
}
