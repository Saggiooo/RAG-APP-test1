/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './app/renderer/index.html',
    './app/renderer/src/**/*.{js,jsx}',
  ],
  theme: {
    extend: {
      colors: {
        // Formato compatibile con opacità (bg-opacity-*)
        bg: 'rgb(15 17 21 / <alpha-value>)',
        panel: 'rgb(21 24 33 / <alpha-value>)',
        soft: 'rgb(29 33 46 / <alpha-value>)',
        text: '#e8e8e8',
        muted: '#9aa0a6',
        chipBlue: '#1e88e5',
        chipAmber: '#f39c12',
        chipPurple: '#8e44ad'
      },
      borderRadius: { '2xl': '1.25rem' }
    }
  },
  plugins: []
}
