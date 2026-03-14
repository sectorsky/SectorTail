import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // Light mode pastel
        pastel: {
          blue: '#BDE0FE',
          pink: '#FFC8DD',
          purple: '#CDB4DB',
          green: '#B9F0C0',
          yellow: '#FDFFB6',
        },
        // Dark mode "yumekawa"
        dream: {
          bg: '#2B2D42',
          surface: '#3D3F5A',
          border: '#5A5C7A',
          neon: {
            pink: '#FF85A1',
            blue: '#85C1FF',
            purple: '#C085FF',
            green: '#85FFCA',
            yellow: '#FFE085',
          },
        },
      },
      borderRadius: {
        '4xl': '2rem',
        '5xl': '2.5rem',
      },
      boxShadow: {
        'puffy': '0 8px 32px rgba(189, 224, 254, 0.4), 0 2px 8px rgba(0,0,0,0.08)',
        'puffy-pink': '0 8px 32px rgba(255, 200, 221, 0.4), 0 2px 8px rgba(0,0,0,0.08)',
        'puffy-dark': '0 8px 32px rgba(132, 193, 255, 0.15), 0 2px 8px rgba(0,0,0,0.4)',
        'btn': '0 4px 0 rgba(0,0,0,0.15), 0 8px 20px rgba(0,0,0,0.1)',
        'btn-dark': '0 4px 0 rgba(0,0,0,0.5), 0 8px 20px rgba(132, 193, 255, 0.2)',
      },
      fontFamily: {
        sans: ['var(--font-nunito)', 'Nunito', 'sans-serif'],
      },
      animation: {
        'bounce-soft': 'bounce-soft 2s infinite',
        'pulse-glow': 'pulse-glow 2s infinite',
        'float': 'float 3s ease-in-out infinite',
      },
      keyframes: {
        'bounce-soft': {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-4px)' },
        },
        'pulse-glow': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.6' },
        },
        'float': {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-8px)' },
        },
      },
      backgroundImage: {
        'gradient-light': 'linear-gradient(135deg, #BDE0FE 0%, #FFC8DD 100%)',
        'gradient-dark': 'linear-gradient(135deg, #2B2D42 0%, #3D3F5A 100%)',
        'card-light': 'linear-gradient(145deg, #ffffff, #f0f8ff)',
        'card-dark': 'linear-gradient(145deg, #3D3F5A, #2B2D42)',
      },
    },
  },
  plugins: [],
}

export default config
