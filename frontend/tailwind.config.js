/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{js,ts,jsx,tsx}", "./components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        grove: "#0c1a16",
        verandah: "#13241f",
        leaf: "#c2ceba",
        moss: "#35584a",
        wick: "#8a6a38",
        ink: "#0f1c18",
        madder: "#7a3a42",
      },
      fontFamily: {
        display: ["var(--font-display-hi)", "var(--font-display-kn)", "serif"],
        body: ["var(--font-body)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
