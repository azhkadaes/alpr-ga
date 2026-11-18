import tailwindcss from "@tailwindcss/vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact from "@vitejs/plugin-react";
import { nitro } from "nitro/vite";
import { defineConfig } from "vite";

export default defineConfig(({ command }) => ({
  // The "@/" alias is declared once, in tsconfig.json.
  resolve: { tsconfigPaths: true },
  server: {
    proxy: {
      "/api": {
        target: process.env["VITE_API_PROXY_TARGET"] ?? "http://127.0.0.1:8000",
        changeOrigin: false,
      },
    },
  },
  plugins: [
    tailwindcss(),
    // src/server.ts wraps TanStack Start's handler: it proxies /api in production
    // and turns SSR failures into the error page.
    tanstackStart({ server: { entry: "server" } }),
    // Nitro only packages the production server (the Docker image runs it with
    // Node); the dev server is Vite's own.
    command === "build" && nitro({ preset: "node-server" }),
    viteReact(),
  ],
}));
