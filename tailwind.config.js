/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 2px 8px rgba(15, 23, 42, 0.035), 0 12px 32px rgba(15, 23, 42, 0.025)",
      },
    },
  },
  plugins: [],
};
