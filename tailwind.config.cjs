const { use } = require('react');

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
        bg: 'var(--color-bg)',
        panel: 'var(--color-panel)',
        soft: 'var(--color-soft)',
        chat: 'var(--color-chat)',
        text: 'var(--color-text)',
        muted: 'var(--color-muted)',
        chipBlue: 'var(--color-chip-blue)',
        chipAmber: 'var(--color-chip-amber)',
        chipPurple: 'var(--color-chip-purple)',
        userchat: 'var(--color-userchat)',
        chatusedmodel: 'var(--color-chat-used-model)',
      },
      borderRadius: { '2xl': '1.25rem' }
    }
  },
  plugins: []
}
