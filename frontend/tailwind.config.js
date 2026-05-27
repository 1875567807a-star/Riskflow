/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#edf8ff",
          100: "#d7efff",
          200: "#b2e2ff",
          300: "#7fd2ff",
          400: "#49b9ff",
          500: "#189df8",
          600: "#0b7fd5",
          700: "#0f65a8",
          800: "#145887",
          900: "#174b70"
        }
      },
      boxShadow: {
        card: "0 10px 30px -12px rgba(15, 23, 42, 0.25)"
      }
    }
  },
  plugins: []
};
