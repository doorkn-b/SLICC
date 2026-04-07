/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        'display': ['"Playfair Display"', 'Georgia', 'serif'],
        'sans': ['Inter', 'system-ui', 'sans-serif'],
      },
      colors: {
        // Forest green - accent only
        'accent': {
          50: '#f0fdf4',
          100: '#dcfce7',
          200: '#bbf7d0',
          300: '#86efac',
          400: '#4ade80',
          500: '#22c55e',
          600: '#16a34a',
          700: '#15803d',
          800: '#166534',
          900: '#14532d',
        },
        // Neutral dark palette - primary backgrounds
        'dark': {
          950: '#09090b',
          900: '#0c0c0e',
          850: '#101012',
          800: '#141416',
          700: '#1c1c1f',
          600: '#252528',
          500: '#3f3f46',
          400: '#52525b',
          300: '#71717a',
          200: '#a1a1aa',
          100: '#d4d4d8',
        },
        // Verdict colors
        'verdict-true': '#22c55e',
        'verdict-false': '#ef4444',
        'verdict-partial': '#f59e0b',
        'verdict-unknown': '#71717a',
      },
      backgroundImage: {
        'subtle-gradient': 'linear-gradient(180deg, #0c0c0e 0%, #09090b 100%)',
        'card-gradient': 'linear-gradient(180deg, rgba(28, 28, 31, 0.8) 0%, rgba(20, 20, 22, 0.6) 100%)',
      },
      boxShadow: {
        'glow': '0 0 20px -5px rgba(34, 197, 94, 0.3)',
        'glow-lg': '0 0 30px -5px rgba(34, 197, 94, 0.4)',
        'soft': '0 4px 20px -2px rgba(0, 0, 0, 0.5)',
        'soft-lg': '0 10px 40px -10px rgba(0, 0, 0, 0.6)',
      },
      animation: {
        'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow': 'glow 2s ease-in-out infinite alternate',
      },
      keyframes: {
        glow: {
          '0%': { boxShadow: '0 0 15px rgba(34, 197, 94, 0.2)' },
          '100%': { boxShadow: '0 0 25px rgba(34, 197, 94, 0.4)' },
        },
      },
    },
  },
  plugins: [],
}
