/** The product name, with the second half in gold. */
export function Wordmark() {
  return (
    <>
      Lecture<span className="gold">Lens</span>
    </>
  );
}

export function PlayMark() {
  return (
    <svg className="playmark" viewBox="0 0 32 36" aria-hidden="true">
      <defs>
        <linearGradient id="playmark-fill" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f3cc7a" />
          <stop offset="1" stopColor="#cf9436" />
        </linearGradient>
      </defs>
      <path
        d="M2 4.5v27c0 2.4 2.6 3.9 4.7 2.6l22-13.5c2-1.2 2-4 0-5.200L6.700 1.900C4.600.600 2 2.100 2 4.500z"
        fill="url(#playmark-fill)"
      />
    </svg>
  );
}

/** Decorative flowing lines used on the dark surfaces. */
export function Waves({ className }: { className: string }) {
  return (
    <svg className={className} viewBox="0 0 400 140" preserveAspectRatio="none" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((i) => (
        <path
          key={i}
          d={`M0 ${112 - i * 5} C 80 ${40 + i * 9}, 160 ${40 + i * 7}, 230 ${82 - i * 3}
              S 340 ${96 - i * 12}, 400 ${34 + i * 8}`}
          fill="none"
          stroke="#d9a548"
          strokeWidth="0.8"
          opacity={0.55 - i * 0.08}
          vectorEffect="non-scaling-stroke"
        />
      ))}
    </svg>
  );
}
