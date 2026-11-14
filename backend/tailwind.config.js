/**
 * Tailwind CSS v3.4 (CLI standalone, sin Node).
 *
 * Compilar (desde backend/):
 *   tailwindcss.exe -i static/src/estuguia.css -o static/dist/estuguia.css --watch
 *   tailwindcss.exe -i static/src/estuguia.css -o static/dist/estuguia.css --minify
 *
 * Sistema visual: wireframe interactivo de ESTUGUIA
 * (docs/diseno/wireframe/estuguia_wireframe.html). Inter para el texto,
 * Plus Jakarta Sans para títulos (font-display), marca azul (brand) con
 * acento índigo (indigoSoft) y neutros slate.
 */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./apps/**/templates/**/*.html",
    "./apps/web/forms.py",
    "./apps/web/views.py",
    "./static/web/js/**/*.js",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ['"Plus Jakarta Sans"', "Inter", "ui-sans-serif", "sans-serif"],
      },
      colors: {
        brand: {
          50: "#eff6ff",
          100: "#dbeafe",
          200: "#bfdbfe",
          400: "#60a5fa",
          500: "#3b82f6",
          600: "#2563eb",
          700: "#1d4ed8",
          900: "#1e3a8a",
        },
        indigoSoft: {
          50: "#eef2ff",
          100: "#e0e7ff",
          200: "#c7d2fe",
          500: "#6366f1",
          600: "#4f46e5",
        },
      },
      animation: {
        "float-slow": "float 7s ease-in-out infinite",
        "float-medium": "float 5.5s ease-in-out infinite",
        "float-reverse": "floatReverse 6.5s ease-in-out infinite",
        "pulse-soft": "pulseSoft 8s ease-in-out infinite",
      },
      keyframes: {
        float: {
          "0%, 100%": { transform: "translateY(0px) rotate(var(--tw-rotate, 0deg))" },
          "50%": { transform: "translateY(-10px) rotate(var(--tw-rotate, 0deg))" },
        },
        floatReverse: {
          "0%, 100%": { transform: "translateY(0px) rotate(var(--tw-rotate, 0deg))" },
          "50%": { transform: "translateY(9px) rotate(var(--tw-rotate, 0deg))" },
        },
        pulseSoft: {
          "0%, 100%": { opacity: "0.65", transform: "scale(1)" },
          "50%": { opacity: "0.9", transform: "scale(1.04)" },
        },
      },
    },
  },
  plugins: [],
};
