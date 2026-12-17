// The shapes returned by the backend (see api/main.py).

export interface Video {
  id: string;
  title: string;
  number: number;
  status: "pending" | "indexed" | "no_captions" | "failed";
}

export interface Course {
  id: string;
  title: string;
  videos: Video[];
}

export interface Moment {
  video_id: string;
  video_title: string;
  video_number: number;
  start: number;
  end: number;
  time: string;
  url: string;
  /** Set for a quiz idea: the link then opens the whole lesson, not one moment. */
  idea?: string;
}

export interface Reply {
  found: boolean;
  answer: string;
  moments: Moment[];
}

export interface Quiz {
  id: string;
  questions: { question: string; options: string[] }[];
  /** The lessons the questions were taken from. */
  lessons?: { video_number: number; video_title: string }[];
}

export interface Marked {
  score: number;
  total: number;
  results: {
    question: string;
    correct: boolean;
    right_answer: string;
    explanation: string;
    moment: Moment;
  }[];
}

export interface LessonReport {
  video_id: string;
  video_title: string;
  video_number: number;
  answered: number;
  correct: number;
  score: number;
  weak: boolean;
  revise: Moment[];
}

export interface Summary {
  quizzes: number;
  answered: number;
  correct: number;
  weak: number;
}

export interface ImportStatus {
  running: boolean;
  done: number;
  total: number;
  message: string;
  error: string | null;
}

export type Page = "ask" | "quiz" | "weak";
