/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        genesis: {
          bg: '#060b19',
          card: '#0d152a',
          border: '#1e293b',
          accent: '#0ea5e9',
          purple: '#8b5cf6',
        },
      },
    },
  },
  plugins: [],
}
