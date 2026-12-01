import { X } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";

import { api, messageOf } from "../api";
import type { ImportStatus } from "../types";
import { ErrorNote } from "./Common";

interface Props {
  open: boolean;
  status: ImportStatus | null;
  onClose: () => void;
  onStarted: (status: ImportStatus) => void;
}

export default function ImportDialog({ open, status, onClose, onStarted }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const urlInput = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState("");
  const [limit, setLimit] = useState("");
  const [problem, setProblem] = useState("");
  const [sending, setSending] = useState(false);

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (open && !element.open) {
      element.showModal();
      urlInput.current?.focus(); // otherwise the close button gets the cursor
    }
    if (!open && element.open) element.close();
  }, [open]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setProblem("");
    setSending(true);
    try {
      onStarted({ ...(await api.startImport(url.trim(), limit ? Number(limit) : null)) });
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setSending(false);
    }
  }

  const running = status?.running ?? false;
  return (
    <dialog ref={dialog} className="dialog" onClose={onClose} aria-labelledby="import-title">
      <div className="dialog-head">
        <h2 id="import-title">Import a playlist</h2>
        <button className="icon-button" onClick={onClose} aria-label="Close">
          <X size={18} />
        </button>
      </div>
      <p className="muted">The videos need captions. You can keep using the app meanwhile.</p>
      <form onSubmit={submit}>
        <label htmlFor="url">YouTube playlist link</label>
        <input
          ref={urlInput}
          id="url"
          required
          maxLength={500}
          placeholder="https://www.youtube.com/playlist?list=…"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
        />
        <label htmlFor="limit">Lessons to import (leave empty for all)</label>
        <input
          id="limit"
          type="number"
          min={1}
          step={1}
          placeholder="All"
          value={limit}
          onChange={(e) => setLimit(e.target.value)}
        />
        <button className="button primary" disabled={sending || running || !url.trim()}>
          {running ? "Import running…" : "Start import"}
        </button>
      </form>
      <ErrorNote message={problem || (running ? "" : (status?.error ?? ""))} />
      {status && (running || status.total > 0) && (
        <div className="import-progress" role="status">
          <progress max={status.total || 1} value={status.total ? status.done : undefined} />
          <p className="muted">
            {running ? status.message : `Last import: ${status.done} of ${status.total} checked.`}
          </p>
        </div>
      )}
    </dialog>
  );
}
