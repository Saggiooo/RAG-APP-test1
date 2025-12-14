/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './app/renderer/index.html',
    './app/renderer/src/**/*.{js,jsx}',
  ],
  theme: {
    extend: {
      // Mappatura delle variabili CSS ai nomi delle classi Tailwind
      colors: {
        // Layout Base
        bg: 'var(--color-bg)',           // usa: bg-bg
        panel: 'var(--color-panel)',     // usa: bg-panel
        soft: 'var(--color-soft)',       // usa: bg-soft
        ultrasoft: 'var(--color-ultrasoft)', // <--- MANCAVA QUESTO (usa: bg-ultrasoft)
        
        // Testo
        text: 'var(--color-text)',       // usa: text-text
        muted: 'var(--color-muted)',     // usa: text-muted
        
        // Chat
        chat: 'var(--color-chat)',       // usa: bg-chat
        userchat: 'var(--color-userchat)', // usa: bg-userchat
        chatusedmodel: 'var(--color-chat-used-model)',

        // Chips e Badge (Colori fissi)
        chipBlue: 'var(--color-chip-blue)',
        chipAmber: 'var(--color-chip-amber)',
        chipPurple: 'var(--color-chip-purple)',
      },
      borderRadius: { 
        '2xl': '1.25rem' 
      },
      // Animazioni (Le hai già fatte bene, le lasciamo così)
      keyframes: {
        'progress-indeterminate': {
          '0%': { transform: 'translateX(-100%) scaleX(0.2)' },
          '50%': { transform: 'translateX(0%) scaleX(0.5)' },
          '100%': { transform: 'translateX(100%) scaleX(0.2)' },
        },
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