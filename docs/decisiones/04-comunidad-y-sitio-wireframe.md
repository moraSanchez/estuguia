# Decisión 04 — Comunidad (consultas y reseñas) y sitio con el diseño del wireframe

| | |
|---|---|
| **Estado** | Decidida por Agustina Miranda; pendiente de revisión de Mora Sanchez en el PR |
| **Fecha** | 2026-11-14 |
| **Documento base** | Propuesta v3.1 — Secciones 3.1, 3.2, 6.2 y 14 |
| **Migración** | `comunidad/0001_initial`, `comunidad/0002_publicacionguardada`, `comunidad/0003_publicacion_carrera`, `comunidad/0004_adjuntopublicacion` |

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
- **Lo publicado o editado desde el sitio se ve al instante** (cambio del
  16/12/2026: antes todo pasaba por moderación previa). El control es
  posterior: las denuncias y el equipo, que puede eliminar cualquier
  publicación o respuesta. Vale también para las **respuestas**. Lo que se
  publica o responde **desde la app** sigue pasando por moderación (estado
  `pendiente`); el autor ve lo suyo marcado "En moderación".
- Una publicación puede llevar **un adjunto** opcional: imagen (JPG, PNG o
  WebP) o PDF, de hasta 10 MB. Se guarda en la base, como las fotos de
  perfil; las imágenes se reducen a 1600 px y pierden sus metadatos.
- Para denunciar desde el sitio hay que elegir un motivo.
- **Una reseña por usuario e instituto**, con puntaje de 1 a 5.
- El autor puede editar (título, categoría y texto) o eliminar su
  publicación mientras esté publicada o en moderación. Lo oculto o
  rechazado lo resuelve el equipo.
- El autor de una **respuesta** también puede editarla o eliminarla. Al
  editarla conserva su estado: la publicada sigue a la vista sin volver a
  moderación. Las respuestas se denuncian igual que las publicaciones; con
  3 denuncias sin revisar vuelven a moderación.
- Con cuenta se pueden guardar publicaciones y verlas en «Guardadas». Es
  privado: nadie más ve qué guardó cada persona.
- Una consulta puede vincularse a un instituto o a una carrera publicada;
  con la carrera queda vinculado el instituto que la dicta. El vínculo no
  se cambia al editar. Por ahora solo se elige desde el sitio, no la app.
- El buscador mira título, detalle, instituto, carrera y categoría, sin
  importar tildes ni mayúsculas.
- El autor declara su relación: aspirante, estudiante o egresado/a.
- Al llegar a **3 denuncias** sin revisar, la publicación se oculta hasta
  que el equipo la revise.
- Los institutos no pueden borrar ni modificar reseñas (no tienen acceso).
- Se muestra solo el primer nombre y la inicial del apellido del autor, con
  su foto de perfil si cargó una (si no, sus iniciales). La foto es pública
  solo mientras tenga algún aporte publicado.

No se implementa: verificación de reseñas con correo institucional,
derecho a réplica de los institutos ni promedio de calificación (necesita
el mínimo de 5 reseñas de la Sección 6.2).

## B. Modelo de datos (app nueva `comunidad`)

| Tabla | Campos principales |
|---|---|
| `PUBLICACION_COMUNIDAD` | `autor` FK, `tipo` (`consulta`, `resena`), `categoria` (`cursada`, `salida_laboral`, `inscripcion`, `profesorados`; solo consultas), `relacion`, `titulo`, `texto`, `instituto` FK (obligatorio en reseñas, opcional en consultas), `carrera` FK (opcional, solo consultas), `puntaje` 1-5 (solo reseñas), `estado` (`pendiente`, `publicada`, `rechazada`, `oculta`), `creada_en`, `moderada_por` FK, `moderada_en` |
| `ADJUNTO_PUBLICACION` | `publicacion` FK única, `nombre`, `tipo_contenido`, `contenido` (binario), `subido_en` |
| `RESPUESTA_COMUNIDAD` | `publicacion` FK, `autor` FK, `relacion`, `texto`, `estado` (`pendiente`, `publicada`, `rechazada`), `creada_en` |
| `VOTO_COMUNIDAD` | `publicacion` FK, `usuario` FK, `creado_en` · `UNIQUE(publicacion, usuario)` |
| `PUBLICACION_GUARDADA` | `publicacion` FK, `usuario` FK, `guardada_en` · `UNIQUE(publicacion, usuario)` |
| `DENUNCIA_COMUNIDAD` | `publicacion` FK, `usuario` FK, `motivo`, `creada_en`, `revisada` · `UNIQUE(publicacion, usuario)` |
| `DENUNCIA_RESPUESTA` | `respuesta` FK, `usuario` FK, `motivo`, `creada_en`, `revisada` · `UNIQUE(respuesta, usuario)` |
| `NOTIFICACION_COMUNIDAD` | `destinatario` FK, `actor` FK, `publicacion` FK, `respuesta` FK, `leida`, `creada_en` · `UNIQUE(destinatario, respuesta)` |

Restricciones en la base: una reseña tiene instituto y puntaje, una
consulta tiene categoría (`publicacion_datos_segun_tipo`), y no hay dos
reseñas del mismo autor para el mismo instituto (`una_resena_por_instituto`).

La moderación se hace desde Django Admin (acciones *Aprobar y publicar* y
*Rechazar*).

### Notificaciones dentro del sitio y la app (2026-12-20)

Cuando alguien responde una publicación (consulta o reseña), su autor
recibe una notificación sin leer; responder lo propio no avisa. Se crea
en `services.responder`, el mismo para el sitio y la app.

- **Qué cuenta:** solo las notificaciones de respuestas y publicaciones
  a la vista (`publicada`). Si el equipo oculta una respuesta o su
  publicación, el aviso desaparece; si se borra la respuesta, también.
- **Punto rojo:** el mismo de «Mis consultas», en la pestaña «Comunidad»
  (barra, menú del celular y barra inferior de la app) y en una campana
  dentro de Comunidad. En el sitio, los dos puntos de la barra salen de
  una sola consulta (`interacciones.services.avisos_sin_leer`). Las
  cuentas institucionales no tienen el punto en la pestaña, solo la
  campana.
- **Dónde se ven:** en «Mis consultas», pestaña «Comunidad», aparte de
  las conversaciones con institutos (pestaña «Institutos»), cada pestaña
  con su punto rojo. La campana de Comunidad lleva ahí. Las cuentas
  institucionales no tienen «Mis consultas»: la campana les abre
  `/comunidad/notificaciones/`. En la app es igual: «Mis consultas» tiene
  las dos pestañas y la campana abre la de «Comunidad».
- **Leer:** al abrir una notificación se ve solo esa publicación
  (`?publicacion=<id>`) con las respuestas desplegadas, y se marcan
  leídas las de esa publicación. También hay «Marcar todas como leídas».
  Cada usuario ve y marca solo las suyas; las ajenas dan 404.
- **Sin push:** no hay notificaciones push (siguen fuera de alcance). La
  app actualiza el contador con `perfil/` (`comunidad_sin_leer`) al
  abrirse, en cada pantalla, al volver a la app, al deslizar para
  actualizar y después de leer.

## C. Panel admin dentro del sitio

La pestaña Panel admin (`/panel/`) es solo para el equipo (`is_staff`).
Muestra los contadores del catálogo y las alertas, y permite publicar
borradores usando **el mismo servicio que Django Admin**
(`catalogo.services.publicar_carreras`): se audita, actualiza
`verificado_en` y no publica carreras sin área, título o duración. Para
editar una carrera, enlaza a Django Admin.

Pestañas del panel: Catálogo, Moderación, Monitoreo y **Solicitudes**
(`/panel/solicitudes/`). Solicitudes muestra el conteo y el seguimiento de
los leads entre estudiantes e institutos: totales (generadas, sin
respuesta del instituto, en conversación, sin enviar), un resumen por
instituto y la lista con filtro por estado, búsqueda y orden. Usa
`interacciones.auditoria`, igual que el Django Admin y la app, y pide el
mismo permiso (`interacciones.view_lead`): ser del equipo no alcanza,
porque son datos personales. Sin ese permiso la pestaña no aparece. Solo
muestra metadatos, nunca el texto de los mensajes; si la persona revocó
el consentimiento, tampoco su nombre ni su correo. «Ver más» abre el
detalle dentro del panel (`/panel/solicitudes/<id>/`) con la apertura, el
estado de cierre y el historial de actividad; el reenvío sigue en el
admin. Reemplaza el seguimiento que
daba la pestaña «Institutos» (vista previa del panel de cada instituto),
que se quitó en `a15611c`.

## D. Otros ajustes del sitio

- El test vocacional calcula el puntaje con reglas fijas en el navegador
  (sin IA). Usa la versión activa de `TestPregunta` si existe; si no, un
  cuestionario de referencia de 12 actividades. Todavía **no guarda el
  resultado** en `TestResultado`.
- La zona "CABA" del buscador incluye la provincia "Ciudad Autónoma de
  Buenos Aires", que es como la guarda el padrón oficial.
- La prueba que exigía que el inicio no mencionara "Comunidad" se
  reemplazó por una que verifica las pestañas del wireframe.
