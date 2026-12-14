import { defineConfig } from "vite";
import tailwind from "@tailwindcss/vite";

export default defineConfig({
  base: "./",
  plugins: [tailwind()],
  // One module makes the same production build portable as a file:// dashboard.
  build: {
    rollupOptions: { output: { inlineDynamicImports: true } },
    chunkSizeWarningLimit: 800,
  },
});
