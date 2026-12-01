import { useCallback, useEffect, useRef, useState } from "react";

import { api, messageOf } from "./api";
import Hero from "./components/Hero";
import ImportDialog from "./components/ImportDialog";
import ProgressPanel from "./components/ProgressPanel";
import Sidebar from "./components/Sidebar";
import AskPage from "./pages/AskPage";
import QuizPage from "./pages/QuizPage";
import WeakTopicsPage from "./pages/WeakTopicsPage";
import type { Course, ImportStatus, Page } from "./types";

const SAVED_COURSE = "lecturelens.course";
const PAGES: Page[] = ["ask", "quiz", "weak"];

// The page is kept in the address (#quiz), so reloading and the back button work.
const pageFromAddress = (): Page =>
  PAGES.find((p) => `#${p}` === window.location.hash) ?? "ask";

function savedCourse(): string {
  try {
    return localStorage.getItem(SAVED_COURSE) ?? "";
  } catch {
    return ""; // storage can be blocked
  }
}

export default function App() {
  const [page, setPage] = useState<Page>(pageFromAddress);
  const [courses, setCourses] = useState<Course[] | null>(null);
  const [courseId, setCourseId] = useState(savedCourse);
  const [connected, setConnected] = useState<boolean | null>(null);
  const [problem, setProblem] = useState("");
  const [importStatus, setImportStatus] = useState<ImportStatus | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [progressVersion, setProgressVersion] = useState(0);
  const wasImporting = useRef(false);

  const loadCourses = useCallback(async () => {
    try {
      setCourses(await api.courses());
      setProblem("");
    } catch (error) {
      setProblem(messageOf(error));
    }
  }, []);

  const checkServer = useCallback(async () => {
    try {
      const status = await api.importStatus();
      setConnected(true);
      setImportStatus(status);
    } catch {
      setConnected(false);
    }
  }, []);

  // Poll often during an import (to show progress), rarely otherwise.
  const importing = importStatus?.running ?? false;
  useEffect(() => {
    void checkServer();
    const timer = setInterval(checkServer, importing ? 2000 : 10000);
    return () => clearInterval(timer);
  }, [checkServer, importing]);

  // Load the courses at the start, and again whenever the server comes back.
  useEffect(() => {
    if (connected !== false) void loadCourses();
  }, [connected, loadCourses]);

  // Lessons appear one by one while importing.
  useEffect(() => {
    if (importing || wasImporting.current) void loadCourses();
    wasImporting.current = importing;
  }, [importing, importStatus?.done, loadCourses]);

  useEffect(() => {
    const onChange = () => setPage(pageFromAddress());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const go = (next: Page) => {
    window.location.hash = next;
    setPage(next);
  };

  const chooseCourse = (next: string) => {
    setCourseId(next);
    try {
      localStorage.setItem(SAVED_COURSE, next);
    } catch {
      /* the choice is simply not remembered */
    }
  };

  const course = courses?.find((c) => c.id === courseId) ?? courses?.[0] ?? null;
  const ready = course?.videos.filter((v) => v.status === "indexed") ?? [];
  const progressChanged = useCallback(() => setProgressVersion((v) => v + 1), []);

  let notice: { title: string; text: string; action?: string } | null = null;
  if (courses === null)
    notice = problem
      ? { title: "Server not reachable", text: problem }
      : { title: "Loading your courses…", text: "" };
  else if (!course)
    notice = {
      title: "Import a playlist to begin",
      text: "Paste the link of a YouTube course whose videos have captions.",
      action: "Import a playlist",
    };
  else if (ready.length === 0)
    notice = {
      title: "No lessons are ready yet",
      text: "Wait for the import to finish. Videos without captions cannot be used.",
      action: "Open import",
    };

  return (
    <div className="app">
      <Sidebar
        courses={courses ?? []}
        course={course}
        readyCount={ready.length}
        page={page}
        importStatus={importStatus}
        onPage={go}
        onCourse={chooseCourse}
        onImport={() => setImportOpen(true)}
      />

      <main className="main">
        <div className="topbar">
          <span className={`status ${connected === false ? "offline" : ""}`} role="status">
            {connected === null ? "Connecting…" : connected ? "Connected" : "Offline"}
          </span>
        </div>

        {page === "ask" && <Hero />}

        {notice || !course ? (
          <section className="card empty">
            <h2>{notice?.title}</h2>
            <p>{notice?.text}</p>
            {notice?.action && (
              <button className="button primary" onClick={() => setImportOpen(true)}>
                {notice.action}
              </button>
            )}
          </section>
        ) : (
          <div className="columns">
            {/* All pages stay mounted, so switching keeps answers and quizzes. The key
                starts them afresh for another course. */}
            <div className="content" key={course.id}>
              <AskPage course={course} lessons={ready} active={page === "ask"} />
              <QuizPage
                course={course}
                lessons={ready}
                active={page === "quiz"}
                onSubmitted={progressChanged}
              />
              <WeakTopicsPage
                course={course}
                active={page === "weak"}
                version={progressVersion}
                onTakeQuiz={() => go("quiz")}
              />
            </div>
            <ProgressPanel
              course={course}
              readyCount={ready.length}
              version={progressVersion}
              onWeakTopics={() => go("weak")}
            />
          </div>
        )}
      </main>

      <ImportDialog
        open={importOpen}
        status={importStatus}
        onClose={() => setImportOpen(false)}
        onStarted={setImportStatus}
      />
    </div>
  );
}
