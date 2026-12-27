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
          DEFAULT: "#17382D",
          50: "#F2F8E8",
          100: "#E3EFCB",
          600: "#17382D",
          700: "#102D22",
          800: "#0B2119",
        },
        agro: {
          DEFAULT: "#5E8B18",
          50: "#F5FAEA",
          100: "#EAF4D5",
          500: "#5E8B18",
          600: "#496D12",
        },
        limefresh: {
          DEFAULT: "#B9F227",
          100: "#F3FBD8",
          300: "#D5F786",
          500: "#B9F227",
        },
        warmbg: "#F6F8F2",
        charcoal: "#141A15",
        mutedbg: "#E9EDE4",
      },
      fontFamily: {
        sans: ["var(--font-jakarta)", "Plus Jakarta Sans", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains)", "JetBrains Mono", "monospace"],
      },
      boxShadow: {
        soft: "0 2px 12px rgba(20, 32, 22, 0.05)",
        card: "0 1px 3px rgba(20, 26, 21, 0.04), 0 8px 28px rgba(20, 32, 22, 0.06)",
      },
    },
  },
  plugins: [],
};

export default config;
