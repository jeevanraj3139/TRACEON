/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          canvas: "#0B0D0C",
          surface: "#111513",
          panel: "#151A17",
          elevated: "#1A201C",
          hover: "#202722",
        },
        border: {
          subtle: "#28302A",
          strong: "#343F37",
        },
        text: {
          primary: "#E8EDE8",
          secondary: "#929B93",
          muted: "#626B64",
        },
        accent: {
          DEFAULT: "#B7E36B",
          hover: "#C9F18A",
          soft: "rgba(183, 227, 107, 0.12)",
          ink: "#0B0D0C",
        },
        status: {
          confirmed: "#4ADE80",
          warning: "#F59E0B",
          critical: "#E05A5A",
          neutral: "#626B64",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
