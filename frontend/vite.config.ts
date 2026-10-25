import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Dev: `npm run dev` on http://localhost:5173, API calls proxied to FastAPI (default :8000,
// override with API_TARGET=http://127.0.0.1:8001 npm run dev).
// Prod: `npm run build` -> dist/, served by FastAPI (python -m backend).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      proxy: { "/api": env.API_TARGET || "http://127.0.0.1:8000" },
    },
    build: { outDir: "dist", emptyOutDir: true },
  };
});
