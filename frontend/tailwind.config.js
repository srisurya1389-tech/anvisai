/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#FAFAFA",
        surface: "#FFFFFF",
        subtle: "#F4F4F5",
        line: { DEFAULT: "#E4E4E7", strong: "#D4D4D8" },
        ink: { DEFAULT: "#09090B", muted: "#52525B", subtle: "#71717A" },
        accent: { DEFAULT: "#1D4ED8", hover: "#1E40AF", soft: "#EFF6FF" },
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
