// Every call to the backend goes through here.

import type { Course, ImportStatus, LessonReport, Marked, Quiz, Reply, Summary } from "./types";

const OFFLINE = "Cannot reach the LectureLens server. Check that it is running.";

export class ApiError extends Error {
  /** 0 when the server could not be reached at all. */
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, body?: unknown, seconds = 30): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(seconds * 1000),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError")
      throw new ApiError("The server took too long to reply.", 0);
    throw new ApiError(OFFLINE, 0);
  }

  const data = await response.json().catch(() => null);
  if (response.ok && data !== null) return data as T;

  const detail: unknown = data?.detail;
  if (typeof detail === "string") throw new ApiError(detail, response.status);
  if (Array.isArray(detail))
    throw new ApiError(detail.map((d) => d.msg).join("; "), response.status);
  // No explanation at all usually means a proxy answered because the server is down.
  throw new ApiError(
    response.status >= 500 ? OFFLINE : `The request failed (HTTP ${response.status}).`,
    response.status >= 500 ? 0 : response.status,
  );
}

const id = encodeURIComponent;

export const api = {
  courses: () => request<Course[]>("/courses"),
  importStatus: () => request<ImportStatus>("/courses/import/status", undefined, 10),
  startImport: (url: string, limit: number | null) =>
    request<ImportStatus>("/courses/import", { url, limit }),
  ask: (course_id: string, question: string) =>
    request<Reply>("/ask", { course_id, question }, 620),
  /** A quiz about one whole lesson (`video_id`), or about a topic across the lessons. */
  createQuiz: (
    course_id: string,
    target: { video_id: string } | { topic: string },
    count: number,
  ) => request<Quiz>("/quiz", { course_id, ...target, count }, 1800),
  submitQuiz: (quizId: string, answers: number[]) =>
    request<Marked>(`/quiz/${id(quizId)}/submit`, { answers }),
  report: (courseId: string) => request<LessonReport[]>(`/progress/${id(courseId)}`),
  summary: (courseId: string) => request<Summary>(`/progress/${id(courseId)}/summary`),
};

export const messageOf = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong.";
