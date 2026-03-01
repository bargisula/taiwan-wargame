/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        military: {
          50: '#f0f4f1',
          100: '#d1ddd4',
          200: '#a3b8a9',
          300: '#6d8e76',
          400: '#456950',
          500: '#2d4a36',
          600: '#233b2b',
          700: '#1a2d20',
          800: '#111e16',
          900: '#0a110d',
        },
        alert: {
          red: '#dc2626',
          amber: '#d97706',
          green: '#16a34a',
        }
      },
      fontFamily: {
        display: ['Noto Sans TC', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      }
    },
  },
  plugins: [],
}
