import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    env: { VITE_API_URL: 'http://server.test' },
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/setupTests.ts"],
  },
});
