import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// During development the page runs on its own port and forwards API calls to the backend.
const backend = process.env.API_URL ?? "http://127.0.0.1:8010";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: Object.fromEntries(
      ["/courses", "/ask", "/quiz", "/progress"].map((path) => [path, backend]),
    ),
  },
});
