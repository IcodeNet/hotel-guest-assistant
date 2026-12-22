/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development, /api goes to the FastAPI app (python -m hotel_assistant.web --fake).
// The built app is served by FastAPI at /ui, so its asset paths start with /ui/.
export default defineConfig({
  base: "/ui/",
  plugins: [react()],
  // assistant-ui and React make one bundle of about 170 kB compressed: fine for a staff screen.
  build: { chunkSizeWarningLimit: 700 },
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/setupTests.ts"],
  },
});
