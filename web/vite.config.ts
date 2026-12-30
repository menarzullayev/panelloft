import { defineConfig } from "vite";

// Relative paths, so the build works under any GitHub Pages address.
export default defineConfig({ base: "./", build: { chunkSizeWarningLimit: 900 } });
