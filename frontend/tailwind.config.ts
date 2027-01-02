import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        forest: {
          DEFAULT: "#204654",
          50: "#EBF6FA",
          100: "#D4EEF7",
          600: "#204654",
          700: "#183540",
          800: "#122932",
        },
        agro: {
          DEFAULT: "#2D6A7F",
          50: "#E8F5FA",
          100: "#A9E0F1",
          500: "#2D6A7F",
          600: "#204654",
        },
        limefresh: {
          DEFAULT: "#CAFFA6",
          100: "#EEFFE3",
          300: "#B4F489",
          500: "#CAFFA6",
        },
        skyfresh: {
          DEFAULT: "#A9E0F1",
          50: "#F0FAFD",
          100: "#D7F1F9",
          300: "#A9E0F1",
          500: "#7CCCE6",
        },
        warmbg: "#F7F9E1",
        charcoal: "#183944",
        mutedbg: "#E9EECF",
      },
      fontFamily: {
        sans: ["var(--font-jakarta)", "Plus Jakarta Sans", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains)", "JetBrains Mono", "monospace"],
      },
      boxShadow: {
        soft: "0 2px 12px rgba(32, 70, 84, 0.06)",
        card: "0 1px 3px rgba(32, 70, 84, 0.05), 0 8px 28px rgba(32, 70, 84, 0.08)",
      },
    },
  },
  plugins: [],
};

export default config;
