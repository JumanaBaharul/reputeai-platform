import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";
export default defineConfig({
  envDir: "frontend",
  plugins: [tailwindcss()],
  server: {
    fs: {
      deny: [
        "**/.env*",
        "**/private/**",
        "**/.git/**",
        "**/*.log",
        "**/*.pem",
        "**/*.key",
        "**/artifacts/**",
        "**/.venv/**",
        "**/*.py",
      ],
    },
    proxy: { "/v1": "http://127.0.0.1:8003" },
  },
});
