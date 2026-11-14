# Wireframe interactivo de ESTUGUIA

Prototipo navegable en un solo archivo HTML (`estuguia_wireframe.html`).
Se abre con doble clic en cualquier navegador; necesita internet para cargar
Tailwind (CDN), las fuentes de Google y los íconos Lucide. **No lo sirve
Django**: es documentación de diseño, con datos de ejemplo.

## Pestañas

| Pestaña | Enlace | Qué muestra |
|---|---|---|
| Inicio | `#inicio` | Hero, propuesta de valor, funcionalidades y explorador rápido |
| Buscar carreras | `#explorador` | Buscador, filtros (zona CABA/GBA, gestión, área, duración) y tarjetas de institutos con sus carreras |
| Test vocacional | `#test` | Cuestionario RIASEC paso a paso (escala 1 a 5), barra de progreso y resultado con áreas recomendadas |
| Comunidad | `#comunidad` | Consultas y reseñas con categorías, votos, respuestas, denuncia y "Crear consulta" con moderación |
| Panel admin | `#admin` | Tarjetas resumen, filtro por estado (borrador / publicada) y tabla de revisión rápida |

## Sistema visual

- **Tipografía:** Inter (texto) y Plus Jakarta Sans (títulos, `font-display`).
- **Color:** `brand` (azul, 600 `#2563eb`), acento `indigoSoft` (600 `#4f46e5`),
  neutros `slate`; estados emerald / amber / rose.
- **Componentes:** botón principal con degradé azul → índigo (`.btn-gradient-primary`),
  píldoras (`rounded-full`), tarjetas `rounded-3xl` con sombra azulada,
  navegación de vidrio (`.glass-nav`, `.barra-vidrio`) y fondo cielo (`.hero-sky-bg`).

## Alcance

- El **test** calcula el puntaje con reglas fijas (sin IA), igual que el MVP
  de la Propuesta v3.1.
- El **panel admin** aplica las reglas del Django Admin real: una carrera sin
  área, título o duración no se puede publicar.
- **Comunidad** (reseñas y foro) corresponde a las Fases 2 y 3 de la
  propuesta: está diseñada para mostrar la visión del producto, pero no forma
  parte del MVP.
