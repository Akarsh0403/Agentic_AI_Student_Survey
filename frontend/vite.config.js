// SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
// Vite config: React plugin + dev-server proxies forwarding /api to FastAPI backend and /agent to LangGraph agent.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const proxyConfig = {
  "/api": process.env.VITE_API_PROXY || "http://localhost:8000",
  "/agent": process.env.VITE_AGENT_PROXY || "http://localhost:8001",
};

export default defineConfig({
  plugins: [react()],
  preview: { proxy: proxyConfig },
  server: {
    port: 5173,
    proxy: proxyConfig,
  },
});