import { ExternalLink, Play, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import type { Moment } from "../types";

function Player({ moment, onClose }: { moment: Moment; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, []);

  const source = `https://www.youtube.com/embed/${encodeURIComponent(moment.video_id)}`;
  return (
    <div className="player" ref={box}>
      <iframe
        src={`${source}?start=${moment.start}&autoplay=1&rel=0`}
        title={moment.idea ? `Lesson ${moment.video_number}` : `Lesson ${moment.video_number} from ${moment.time}`}
        allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
        // YouTube refuses to play embedded videos without a referrer.
        referrerPolicy="strict-origin-when-cross-origin"
      />
      <div className="player-bar">
        <a href={moment.url} target="_blank" rel="noreferrer">
          Open on YouTube <ExternalLink size={14} />
        </a>
        <button className="link" onClick={onClose}>
          <X size={15} /> Close video
        </button>
      </div>
    </div>
  );
}

/** Moments that can be played. `active` is false when the page is hidden. */
export default function Moments({ moments, active }: { moments: Moment[]; active: boolean }) {
  const [playing, setPlaying] = useState<{ moment: Moment; request: number } | null>(null);

  // Leaving the page stops the video instead of letting it play unseen.
  useEffect(() => {
    if (!active) setPlaying(null);
  }, [active]);

  return (
    <>
      {playing && (
        // A new key on every click restarts the video, even for the same moment.
        <Player key={playing.request} moment={playing.moment} onClose={() => setPlaying(null)} />
      )}
      <ul className="moments">
        {moments.map((m) => {
          const current =
            playing?.moment.video_id === m.video_id &&
            playing.moment.start === m.start &&
            playing.moment.idea === m.idea;
          return (
            <li key={`${m.video_id}-${m.start}-${m.idea ?? ""}`}>
              <button
                className={current ? "moment current" : "moment"}
                onClick={() => setPlaying({ moment: m, request: Date.now() })}
              >
                <span className="moment-time">
                  <Play size={13} fill="currentColor" />
                  {m.time}
                </span>
                <span className="moment-title">
                  {m.idea ? (
                    m.idea
                  ) : (
                    <>
                      <strong>Lesson {m.video_number}</strong> {m.video_title}
                    </>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </>
  );
}
