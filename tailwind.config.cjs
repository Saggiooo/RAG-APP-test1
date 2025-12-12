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
      borderRadius: { '2xl': '1.25rem' },
      // --- AGGIUNGI QUESTO ---
      keyframes: {
        'progress-indeterminate': {
          '0%': { transform: 'translateX(-100%) scaleX(0.2)' },
          '50%': { transform: 'translateX(0%) scaleX(0.5)' },
          '100%': { transform: 'translateX(100%) scaleX(0.2)' },
        },
        // ... dentro theme.extend.keyframes ...
        'slideUp': {
          '0%': { transform: 'translateY(100%)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        'shrinkWidth': {
          '0%': { width: '100%' },
          '100%': { width: '0%' },
        }
      },
      animation: {
        'progress-indeterminate': 'progress-indeterminate 1.5s infinite linear',
        'slideUp': 'slideUp 0.3s ease-out forwards',
        'shrinkWidth': 'shrinkWidth 12s linear forwards',
      }
    }
  },
  plugins: []
}
