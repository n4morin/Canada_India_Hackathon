import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The build goes to ../static, which server.py serves. In `npm run dev`, API calls are forwarded to it.
const api = ["/board", "/cases", "/documents", "/read_note", "/examples", "/predict", "/explain", "/model", "/ui", "/guidelines", "/overrides", "/learning-report", "/inbox", "/check"];

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  // The Flask intake portal also serves its stylesheet from this directory.
  build: { outDir: "../static", emptyOutDir: false, chunkSizeWarningLimit: 1500 },
  server: { proxy: Object.fromEntries(api.map((path) => [path, "http://127.0.0.1:8001"])) },
});
