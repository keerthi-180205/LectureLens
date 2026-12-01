// Small pure functions, tested in lib.test.ts.

import type { Video } from "./types";

const NOT_A_TOPIC = /exercise|practice|project|install|roadmap|what is programming|welcome/i;

/** The subject of a lesson title: "Java Methods Explained | Part 2" -> "Java Methods". */
export function topicOf(title: string): string {
  return title
    .split("|")[0]
    .replace(/\([^)]*\)/g, "")
    .replace(/\s+(explained|tutorial)\b.*$/i, "")
    .split(/,|&| - |:/)[0]
    .trim();
}

/** Example questions taken from the lessons that can actually be searched. */
export function exampleQuestions(videos: Video[], count = 3): string[] {
  const topics = [
    ...new Set(
      videos
        .filter((v) => v.status === "indexed" && !NOT_A_TOPIC.test(v.title))
        .map((v) => topicOf(v.title))
        .filter((topic) => topic.length > 2 && topic.length <= 48),
    ),
  ];
  // Spread the examples across the course instead of taking the first few lessons.
  const picked =
    topics.length <= count
      ? topics
      : Array.from(
          { length: count },
          (_, i) => topics[Math.floor(((i + 0.5) * topics.length) / count)],
        );
  return picked.map((topic) => `Explain ${topic}`);
}

/** Percentage of right answers, or null when nothing has been answered. */
export function percent(correct: number, answered: number): number | null {
  return answered > 0 ? Math.round((100 * correct) / answered) : null;
}

export type Block =
  | { type: "paragraph"; text: string }
  | { type: "list"; items: string[] }
  | { type: "code"; text: string };

/** Split a model's reply into paragraphs, bullet lists and code blocks. */
export function toBlocks(reply: string): Block[] {
  const blocks: Block[] = [];
  // Odd-numbered parts are the ones between ``` fences.
  reply.split("```").forEach((part, i) => {
    if (i % 2 === 1) {
      const code = part.replace(/^[\w+-]*\n/, "").replace(/\n+$/, "");
      if (code) blocks.push({ type: "code", text: code });
      return;
    }
    let text: string[] = [];
    let items: string[] = [];
    const flush = () => {
      if (text.length) blocks.push({ type: "paragraph", text: text.join(" ") });
      if (items.length) blocks.push({ type: "list", items });
      text = [];
      items = [];
    };
    for (const line of part.split("\n").map((l) => l.trim())) {
      const bullet = line.match(/^(?:[-*•]|\d+\.)\s+(.*)$/);
      // A blank line, or a change between text and bullets, ends the current block.
      if (!line || (bullet ? text.length : items.length)) flush();
      if (bullet) items.push(bullet[1]);
      else if (line) text.push(line);
    }
    flush();
  });
  return blocks;
}

export interface Span {
  type: "text" | "bold" | "code";
  text: string;
}

/** Find **bold** and `code` inside a line. */
export function toSpans(line: string): Span[] {
  return line
    .split(/(\*\*[^*]+\*\*|`[^`]+`)/)
    .filter(Boolean)
    .map((part): Span => {
      if (part.length > 4 && part.startsWith("**") && part.endsWith("**"))
        return { type: "bold", text: part.slice(2, -2) };
      if (part.length > 2 && part.startsWith("`") && part.endsWith("`"))
        return { type: "code", text: part.slice(1, -1) };
      return { type: "text", text: part };
    });
}
