import assert from "node:assert/strict";
import { test } from "node:test";

import { exampleQuestions, percent, toBlocks, toSpans, topicOf } from "./lib.ts";
import type { Video } from "./types.ts";

const lesson = (number: number, title: string, status: Video["status"] = "indexed"): Video => ({
  id: `v${number}`,
  title,
  number,
  status,
});

test("topicOf keeps only the subject of a title", () => {
  assert.equal(topicOf("Java Methods Explained | Creating & Calling | Tutorial #20"), "Java Methods");
  assert.equal(topicOf("Java Variables, Data Types & Identifiers Explained"), "Java Variables");
  assert.equal(topicOf("Arrays in Java (Kannada)"), "Arrays in Java");
});

test("example questions come only from searchable topic lessons", () => {
  const videos = [
    lesson(1, "Install Java | Part 1"),
    lesson(2, "Java Loops | Part 2"),
    lesson(3, "Java Exercise 1: Calculator"),
    lesson(4, "Java Generics | Part 4", "pending"),
  ];
  assert.deepEqual(exampleQuestions(videos), ["Explain Java Loops"]);
  assert.deepEqual(exampleQuestions([]), []);
});

test("example questions are spread across a long course", () => {
  const videos = Array.from({ length: 9 }, (_, i) => lesson(i, `Topic ${i}`));
  assert.deepEqual(exampleQuestions(videos), [
    "Explain Topic 1",
    "Explain Topic 4",
    "Explain Topic 7",
  ]);
});

test("percent handles no answers", () => {
  assert.equal(percent(0, 0), null);
  assert.equal(percent(2, 3), 67);
});

test("toBlocks separates text, lists and code", () => {
  const reply = "First line\nsame paragraph.\n\n- one\n- two\nAfter.\n```java\nint x = 1;\n\nx++;\n```";
  assert.deepEqual(toBlocks(reply), [
    { type: "paragraph", text: "First line same paragraph." },
    { type: "list", items: ["one", "two"] },
    { type: "paragraph", text: "After." },
    { type: "code", text: "int x = 1;\n\nx++;" },
  ]);
  assert.deepEqual(toBlocks(""), []);
});

test("toSpans marks bold and code, and leaves other symbols alone", () => {
  assert.deepEqual(toSpans("Use **for** with `i++` in List<String> a * b"), [
    { type: "text", text: "Use " },
    { type: "bold", text: "for" },
    { type: "text", text: " with " },
    { type: "code", text: "i++" },
    { type: "text", text: " in List<String> a * b" },
  ]);
});
