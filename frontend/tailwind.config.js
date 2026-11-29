/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        soc: {
          bg: "#070B14",
          surface: "#0B1220",
          panel: "#111B2E",
          border: "#1E2D4A",
          cyan: "#00D4FF",
          violet: "#7C5CFF",
          success: "#22C55E",
          warning: "#F59E0B",
          critical: "#EF4444",
        },
      },
      fontFamily: {
        sans: ["Inter", "Manrope", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
      },
      boxShadow: {
        glow: "0 0 24px rgba(0, 212, 255, 0.14)",
        "glow-violet": "0 0 24px rgba(124, 92, 255, 0.16)",
        "glow-critical": "0 0 20px rgba(239, 68, 68, 0.22)",
      },
    },
  },
  plugins: [],
};
