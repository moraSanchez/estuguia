/**
 * Tailwind CSS v3.4 (CLI standalone, sin Node).
 *
 * Compilar (desde backend/):
 *   tailwindcss.exe -i static/src/estuguia.css -o static/dist/estuguia.css --watch
 *   tailwindcss.exe -i static/src/estuguia.css -o static/dist/estuguia.css --minify
 *
 * Diseño base: maquetado ESTUGUIA (paleta blue-600 / blue-900 sobre gray-50,
 * tipografía Plus Jakarta Sans).
 */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./apps/**/templates/**/*.html",
    "./apps/web/forms.py",
    "./static/web/js/**/*.js",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          '"Plus Jakarta Sans"',
          "ui-sans-serif",
          "system-ui",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};
