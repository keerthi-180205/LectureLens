import { Play } from "lucide-react";

import { Waves, Wordmark } from "./Logo";

export default function Hero() {
  return (
    <header className="hero">
      <div className="hero-text">
        <h1>
          <Wordmark />
        </h1>
        <p className="hero-slogan">Ask. Learn. Revise.</p>
        <p className="hero-about">
          Get quick answers from your YouTube course, take quizzes, and focus on what you find
          difficult.
        </p>
      </div>
      <div className="hero-play" aria-hidden="true">
        <Play size={42} fill="currentColor" />
      </div>
      <Waves className="hero-waves" />
    </header>
  );
}
