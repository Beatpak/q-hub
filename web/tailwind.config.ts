import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "media",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        border: "var(--border)",
        surface: "var(--surface)",
        muted: "var(--muted)",
      },
    },
  },
  plugins: [],
};

export default config;
