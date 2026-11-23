/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        navy: { 950: '#070D18', 900: '#0B1220', 800: '#111C31', 700: '#1A2942', 600: '#263A5B' },
        brand: { 50: '#EFF6FF', 100: '#DBEAFE', 500: '#3B82F6', 600: '#2563EB', 700: '#1D4ED8' },
        energy: { 50: '#ECFDF5', 500: '#10B981', 600: '#059669' },
        warn: { 50: '#FFFBEB', 500: '#F59E0B', 600: '#D97706' },
        danger: { 50: '#FEF2F2', 500: '#EF4444', 600: '#DC2626' },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(15,23,42,.04), 0 8px 24px rgba(15,23,42,.05)',
      },
    },
  },
  plugins: [],
}
