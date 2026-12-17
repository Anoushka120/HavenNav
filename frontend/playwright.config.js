import { defineConfig } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";
process.env.TEST_SECRET ||= randomUUID();
const python =
  process.platform === "win32"
    ? ".venv\\Scripts\\python.exe"
    : ".venv/bin/python";
export default defineConfig({
  testDir: "./tests",
  timeout: 65000,
  expect: { timeout: 12000 },
  use: {
    channel: process.env.PW_CHANNEL || "chrome",
    baseURL: "http://127.0.0.1:5188",
  },
  webServer: [
    {
      command:
        python +
        " -m scripts.seed_database && " +
        python +
        " -m uvicorn backend.local_api:app --port 8021",
      cwd: "..",
      url: "http://127.0.0.1:8021/health",
      env: {
        DATABASE_URL: "sqlite:///" + join(tmpdir(), randomUUID() + ".db"),
        ORGANIZER_PASSWORD: process.env.TEST_SECRET,
        CORS_ORIGINS: "http://127.0.0.1:5188",
      },
    },
    {
      command: "npm run dev -- --port 5188",
      url: "http://127.0.0.1:5188",
      env: {
        VITE_API_URL: "http://127.0.0.1:8021",
        HAVENNAV_VITE_CACHE: join(tmpdir(), "havennav-vite-tests"),
      },
    },
  ],
});
