import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// During local dev we proxy /api and /ws to the backend so the frontend can use
// same-origin relative URLs. In production VITE_API_BASE_URL points at the
// deployed backend.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.VITE_DEV_BACKEND ?? "http://localhost:8000",
        changeOrigin: true,
        ws: true,
      },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    chunkSizeWarningLimit: 1600,
    rollupOptions: {
      output: {
        manualChunks: {
          // Plotly is the heavyweight; keep it in its own long-cached chunk.
          plotly: ["plotly.js/dist/plotly-basic.min.js", "react-plotly.js"],
          react: ["react", "react-dom", "react-router-dom"],
        },
      },
    },
  },
});
