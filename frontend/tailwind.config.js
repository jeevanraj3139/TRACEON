/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          canvas: "#141415",
          surface: "#0F0F10",
          panel: "#19191B",
          elevated: "#232325",
          hover: "#2A2A2D",
        },
        border: {
          subtle: "rgba(237, 237, 237, 0.08)",
          strong: "rgba(237, 237, 237, 0.14)",
        },
        text: {
          primary: "#EDEDED",
          secondary: "#A1A1A6",
          muted: "#85858B",
        },
        accent: {
          DEFAULT: "#2DD4BF",
          hover: "#5EEAD4",
          soft: "rgba(45, 212, 191, 0.12)",
          ink: "#0F0F10",
        },
        status: {
          confirmed: "#4CC38A",
          warning: "#E5A93C",
          critical: "#E5484D",
          neutral: "#85858B",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      transitionTimingFunction: {
        calm: "cubic-bezier(0.22, 1, 0.36, 1)",
      },
    },
  },
  plugins: [],
};
