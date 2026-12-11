export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        clinical: {
          DEFAULT: '#0F766E',
          dark: '#115E59',
          soft: '#CCFBF1',
        },
        saffron: { DEFAULT: '#D97706', soft: '#FEF3C7', dark: '#92400E' },
        ink: { DEFAULT: '#0F172A', soft: '#334155' },
        paper: '#F8FAFC',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        deva: ['"Noto Sans Devanagari"', 'sans-serif'],
        guj: ['"Noto Sans Gujarati"', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
