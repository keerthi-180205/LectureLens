import { LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

import { toBlocks, toSpans } from "../lib";

export function CardHeading(props: { icon: ReactNode; title: string; subtitle: string }) {
  return (
    <div className="card-heading">
      <span className="badge">
        <span>{props.icon}</span>
      </span>
      <div>
        <h2>{props.title}</h2>
        <p>{props.subtitle}</p>
      </div>
    </div>
  );
}

export function Loading({ text }: { text: string }) {
  return (
    <p className="loading" role="status">
      <LoaderCircle size={18} className="spin" />
      {text}
    </p>
  );
}

export function ErrorNote({ message }: { message: string }) {
  if (!message) return null;
  return (
    <p className="error" role="alert">
      {message}
    </p>
  );
}

function Line({ text }: { text: string }) {
  return toSpans(text).map((span, i) => {
    if (span.type === "bold") return <strong key={i}>{span.text}</strong>;
    if (span.type === "code") return <code key={i}>{span.text}</code>;
    return span.text;
  });
}

/** Shows the model's reply. Everything is rendered as text, never as HTML. */
export function RichText({ text }: { text: string }) {
  return toBlocks(text).map((block, i) => {
    if (block.type === "code")
      return (
        <pre key={i}>
          <code>{block.text}</code>
        </pre>
      );
    if (block.type === "list")
      return (
        <ul key={i}>
          {block.items.map((item, n) => (
            <li key={n}>
              <Line text={item} />
            </li>
          ))}
        </ul>
      );
    return (
      <p key={i}>
        <Line text={block.text} />
      </p>
    );
  });
}
