# Decisión 04 — Comunidad (consultas y reseñas) y sitio con el diseño del wireframe

| | |
|---|---|
| **Estado** | Decidida por Agustina Miranda; pendiente de revisión de Mora Sanchez en el PR |
| **Fecha** | 2026-11-14 |
| **Documento base** | Propuesta v3.1 — Secciones 3.1, 3.2, 6.2 y 14 |
| **Migración** | `comunidad/0001_initial` |

## Contexto

El wireframe interactivo (`docs/diseno/wireframe/estuguia_wireframe.html`)
tiene cinco pestañas: Inicio, Buscar carreras, Test vocacional, Comunidad y
Panel admin. El equipo decidió llevarlo **tal cual** al sitio de Django,
incluida la pestaña Comunidad con foro y reseñas.

## A. Comunidad entra al alcance (cambio respecto de la Propuesta v3.1)

En la Propuesta v3.1 las **reseñas** son de la Fase 2 (Sección 3.2, RF23) y
el **foro** de la Fase 3, y la Sección 3.1 las excluye del MVP. Esta
decisión las incorpora. **Conviene validarla con la cátedra**, porque
modifica el alcance aprobado.

Se implementan con las reglas de la Sección 6.2:

- Solo usuarios registrados (mayores de 18) publican, votan, responden o
  denuncian; la lectura es pública.
- **Todo aporte pasa por moderación** (estado `pendiente`) antes de verse.
  El autor ve los suyos marcados "En moderación".
- **Una reseña por usuario e instituto**, con puntaje de 1 a 5.
- El autor declara su relación: aspirante, estudiante o egresado/a.
- Al llegar a **3 denuncias** sin revisar, la publicación se oculta hasta
  que el equipo la revise.
- Los institutos no pueden borrar ni modificar reseñas (no tienen acceso).
- Se muestra solo el primer nombre y la inicial del apellido del autor.

No se implementa: verificación de reseñas con correo institucional,
derecho a réplica de los institutos ni promedio de calificación (necesita
el mínimo de 5 reseñas de la Sección 6.2).

## B. Modelo de datos (app nueva `comunidad`)

| Tabla | Campos principales |
|---|---|
| `PUBLICACION_COMUNIDAD` | `autor` FK, `tipo` (`consulta`, `resena`), `categoria` (`cursada`, `salida_laboral`, `inscripcion`, `profesorados`; solo consultas), `relacion`, `titulo`, `texto`, `instituto` FK (solo reseñas), `puntaje` 1-5 (solo reseñas), `estado` (`pendiente`, `publicada`, `rechazada`, `oculta`), `creada_en`, `moderada_por` FK, `moderada_en` |
| `RESPUESTA_COMUNIDAD` | `publicacion` FK, `autor` FK, `relacion`, `texto`, `estado` (`pendiente`, `publicada`, `rechazada`), `creada_en` |
| `VOTO_COMUNIDAD` | `publicacion` FK, `usuario` FK, `creado_en` · `UNIQUE(publicacion, usuario)` |
| `DENUNCIA_COMUNIDAD` | `publicacion` FK, `usuario` FK, `motivo`, `creada_en`, `revisada` · `UNIQUE(publicacion, usuario)` |

Restricciones en la base: una reseña tiene instituto y puntaje, una
consulta tiene categoría (`publicacion_datos_segun_tipo`), y no hay dos
reseñas del mismo autor para el mismo instituto (`una_resena_por_instituto`).

La moderación se hace desde Django Admin (acciones *Aprobar y publicar* y
*Rechazar*).

## C. Panel admin dentro del sitio

La pestaña Panel admin (`/panel/`) es solo para el equipo (`is_staff`).
Muestra los contadores del catálogo y las alertas, y permite publicar
borradores usando **el mismo servicio que Django Admin**
(`catalogo.services.publicar_carreras`): se audita, actualiza
`verificado_en` y no publica carreras sin área, título o duración. Para
editar una carrera, enlaza a Django Admin.

## D. Otros ajustes del sitio

- El test vocacional calcula el puntaje con reglas fijas en el navegador
  (sin IA). Usa la versión activa de `TestPregunta` si existe; si no, un
  cuestionario de referencia de 12 actividades. Todavía **no guarda el
  resultado** en `TestResultado`.
- La zona "CABA" del buscador incluye la provincia "Ciudad Autónoma de
  Buenos Aires", que es como la guarda el padrón oficial.
- La prueba que exigía que el inicio no mencionara "Comunidad" se
  reemplazó por una que verifica las pestañas del wireframe.
