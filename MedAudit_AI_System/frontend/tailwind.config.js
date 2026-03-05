/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        "bg-base": "#0A0F1C",
        "bg-surface": "#111827",
        "bg-elevated": "#1F2937",
        "bg-overlay": "#374151",
        "border": "#4B5563",
        "text-primary": "#F9FAFB",
        "text-secondary": "#D1D5DB",
        "text-muted": "#9CA3AF",
        "accent-cyan": "#06B6D4",
        "accent-red": "#EF4444",
        "accent-green": "#10B981",
        "accent-gold": "#F59E0B",
        "accent-purple": "#8B5CF6",
        "accent-blue": "#3B82F6",
      },
      fontFamily: {
        display: ["Inter", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      boxShadow: {
        'soft': '0 2px 15px -3px rgba(0, 0, 0, 0.07), 0 10px 20px -2px rgba(0, 0, 0, 0.04)',
        'medium': '0 4px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)',
        'strong': '0 10px 40px -10px rgba(0, 0, 0, 0.2)',
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        'gradient-conic': 'conic-gradient(from 180deg at 50% 50%, var(--tw-gradient-stops))',
      },
    },
  },
  plugins: [],
};
