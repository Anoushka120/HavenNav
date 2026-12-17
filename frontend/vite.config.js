import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  cacheDir: process.env.HAVENNAV_VITE_CACHE || "node_modules/.vite",
  plugins: [react(), tailwindcss()],
  server: { host: "127.0.0.1", strictPort: true },
});
