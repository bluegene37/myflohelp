// Gene - Dec 12, 2026: Tailwind CSS theme derived from myFLO emerald-to-leaf-green brand palette
import typography from '@tailwindcss/typography'

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{vue,js,ts}'],
  theme: {
    extend: {
      colors: {
        myflo: {
          50: '#ECF7F1',
          100: '#D4EFE0',
          200: '#A9DFC3',
          300: '#72CA9B',
          400: '#52B667',
          500: '#0E945D',
          600: '#0A8F5C',
          700: '#077349',
          800: '#055C3A',
          900: '#04472D',
          950: '#0B1411'
        }
      },
      fontFamily: {
        sans: ['Inter', 'Plus Jakarta Sans', 'Segoe UI', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Consolas', 'monospace']
      }
    }
  },
  plugins: [typography]
}
