# Decisión 01 — Ajustes y extensiones al DER del MVP

| | |
|---|---|
| **Estado** | Aprobada por el equipo (Agustina Miranda y Mora Sanchez) |
| **Fecha** | 2026-11-13 |
| **Documento base** | Propuesta de Proyecto ESTUGUIA v3.x — Sección 14, Figura 2 (`docs/der/der-mvp.png`) |
| **Alcance** | Fase 1 (MVP) |

## Contexto

El DER de la Sección 14 es el modelo lógico del MVP. Al llevarlo a Django
(ORM + Django Admin + Django REST Framework) y cruzarlo con los
requerimientos funcionales (Sección 12), los casos de uso (Sección 13) y las
reglas de negocio (Sección 6), aparecieron tres tipos de ajuste:

1. **Adaptaciones técnicas**: no cambian el modelo lógico, solo cómo se
   implementa (decisiones A y B).
2. **Extensiones**: campos o tablas que el DER no tiene, pero que hacen falta
   para cumplir requerimientos de Fase 1 ya aprobados (decisión C).
3. **Dominios de los `enum`**: el DER indica el tipo `enum` sin listar los
   valores; se deducen del texto de la propuesta (decisión D).

Cada ajuste indica qué sección de la propuesta lo justifica.

---

## A. `USUARIO.firebase_uid` se reemplaza por `USUARIO.google_sub`

| DER original | Implementación |
|---|---|
| `firebase_uid string UK` | `google_sub string UK, opcional (NULL)` |

**Motivo.** La Sección 7 define la autenticación como *Google Sign-In
(OAuth 2.0) y correo/contraseña de Django, con tokens JWT para la API*.
Firebase recién aparece en la Fase 2, y solo para notificaciones push
(Firebase Cloud Messaging). En la Fase 1 no hay Firebase Authentication, así
que no existe un `firebase_uid` que guardar.

`google_sub` es el identificador estable que Google devuelve en el claim `sub`
del ID token. Queda vacío para los usuarios que se registran con correo y
contraseña, y es único cuando tiene valor.

**Requerimientos:** RF01, RF02, RNF03.

---

## B. Claves primarias compuestas → `id` autoincremental + `UniqueConstraint`

| Tabla | PK en el DER | Implementación |
|---|---|---|
| `OFERTA_SEDE` | (`carrera_id`, `sede_id`) | `id` PK + `UNIQUE (carrera_id, sede_id)` |
| `FAVORITO` | (`usuario_id`, `carrera_id`) | `id` PK + `UNIQUE (usuario_id, carrera_id)` |
| `TEST_RESPUESTA` | (`resultado_id`, `pregunta_id`) | `id` PK + `UNIQUE (resultado_id, pregunta_id)` |

**Motivo.** Django Admin (panel de administración, RF14) y Django REST
Framework (API para Android) necesitan una clave primaria de una sola
columna para editar, enlazar y serializar registros. Con la restricción de
unicidad sobre el par original se mantiene la regla del modelo lógico: no
puede haber dos filas para la misma combinación.

**Impacto en el modelo lógico:** ninguno. Se agrega una clave técnica
(*surrogate key*).

---

## C. Extensiones aprobadas (5)

### C1. Áreas de interés del usuario — RF03

**Nueva tabla intermedia `USUARIO_AREA_INTERES`** (N:M entre `USUARIO` y
`AREA_ESTUDIO`).

| Campo | Tipo | Nota |
|---|---|---|
| `id` | int PK | |
| `usuario_id` | int FK → USUARIO | |
| `area_id` | int FK → AREA_ESTUDIO | `UNIQUE (usuario_id, area_id)` |

**Motivo.** La RF03 dice: *"El usuario debe poder editar su perfil (nombre,
zona, áreas de interés)"*. El DER ya tiene nombre (`nombre`) y zona
(`localidad_id`), pero no tiene dónde guardar las áreas de interés.

### C2. Canales oficiales de contacto del instituto — RF11

**Nuevos campos en `INSTITUTO`.**

| Campo | Tipo | Nota |
|---|---|---|
| `email_contacto` | string, opcional | Correo público de informes o admisión |
| `telefono` | string, opcional | |
| `redes_sociales` | json, opcional | Ej.: `{"instagram": "https://…", "facebook": "https://…"}` |

**Motivo.** La RF11 dice: *"Para institutos sin convenio, el sistema debe
mostrar sus canales oficiales de contacto en lugar de generar un lead"*. El
DER solo tiene `sitio_web`, y la Sección 5.2 (fuente 4) menciona redes
sociales y otros canales oficiales.

No se confunde con `CONVENIO.email_contacto`: ese es el contacto privado que
**recibe los leads**. Los campos de C2 son públicos y se muestran en la
ficha.

### C3. Devolución de la IA y respuestas abiertas — RF21, Sección 6.4

**Nuevos campos en `TEST_RESULTADO`.**

| Campo | Tipo | Nota |
|---|---|---|
| `respuestas_abiertas` | json, opcional | Las 1 o 2 preguntas abiertas que agrega la IA y lo que respondió el usuario: `[{"pregunta": "…", "respuesta": "…"}]` |
| `devolucion_ia` | text, opcional | Devolución personalizada generada por la IA |

**Motivo.** La Sección 6.4 dice: *"Las respuestas abiertas y la devolución se
guardan junto al resultado, y el usuario puede borrarlas"*. La RF21 exige
generar esa devolución. El DER guarda los puntajes (`puntajes`), pero no la
devolución ni las respuestas abiertas.

La IA **no modifica** `puntajes`. Los campos de C3 son independientes del
cálculo RIASEC.

### C4. Estado del test para retomarlo — CU05 (flujo alternativo 3a)

**Nuevo campo en `TEST_RESULTADO`.**

| Campo | Tipo | Nota |
|---|---|---|
| `estado` | enum (`en_curso`, `completo`) | Valor por defecto: `en_curso` |

**Motivo.** El CU05 (3a) dice: *"El estudiante abandona: se guarda el
progreso por 7 días para retomarlo"*. Las respuestas parciales se guardan en
`TEST_RESPUESTA`, que cuelga de un resultado `en_curso`. Si pasan 7 días
desde `TEST_RESULTADO.fecha` sin completarse, el resultado se descarta. Solo
los resultados `completo` aparecen en el historial (RF07).

### C5. Embeddings para el RAG con pgvector — Sección 4, Sección 7, RF21

**Nueva tabla `CARRERA_EMBEDDING`** (1:1 con `CARRERA`), en la app
`vocacional`.

| Campo | Tipo | Nota |
|---|---|---|
| `id` | int PK | |
| `carrera_id` | int FK → CARRERA, `UNIQUE` | |
| `contenido` | text | Texto que se vectorizó (nombre, título, área, requisitos, instituto, sedes) |
| `embedding` | vector(768) | Columna pgvector |
| `modelo` | string | Modelo de embeddings usado, para poder recalcular si se cambia de proveedor (RNF14) |
| `actualizado_en` | datetime | |

**Motivo.** La Sección 7 elige *"Google Gemini con RAG sobre pgvector"*, y la
Sección 6.4 exige que la IA *"solo recomiende carreras de la base de datos de
ESTUGUIA"*. Para buscar por similitud semántica hay que guardar un vector por
carrera, y el DER no lo contempla.

Se usa una tabla aparte, y no una columna en `CARRERA`, para que el catálogo
académico no dependa del proveedor de IA (capa de abstracción, RNF14). La
dimensión 768 se puede configurar (el modelo de embeddings de Gemini permite
reducir la dimensión de salida).

### C6. Prioridad y motivo de descarte de las alertas — CU13, Sección 5.3.4

**Nuevos campos en `ALERTA_CAMBIO`** (aprobados después de la primera
revisión).

| Campo | Tipo | Nota |
|---|---|---|
| `prioridad` | enum (`alta`, `media`, `baja`) | Valor por defecto: `media` |
| `motivo_descarte` | text, opcional | Se completa al pasar la alerta a `descartada` |

**Motivo.** La Sección 5.3.4 dice: *"Las alertas que afectan fechas de
inscripción o bajas de carreras se marcan como prioritarias"*. El CU13
(paso 1) dice: *"La administradora abre la bandeja de alertas, ordenada por
prioridad"*. El flujo 3a dice: *"la administradora descarta la alerta con un
motivo"*. El DER no tenía dónde guardar ninguno de los dos datos.

Criterio sugerido para asignar la prioridad desde el monitoreo:

- `alta`: cambios en páginas de inscripción o desaparición de una carrera.
- `media`: cambios en la oferta académica.
- `baja`: cambios menores o de formato.

La administradora puede corregir la prioridad desde el panel.

Como `prioridad` se guarda como texto, el orden alfabético no coincide con
el orden de importancia. Para ordenar la bandeja hay que usar una expresión
`Case/When` en el selector (`alta` → `media` → `baja`).

---

## D. Valores de los `enum`

Los valores se guardan en minúscula y sin tildes, que es la convención de
`TextChoices` en Django. En la interfaz se muestran con su etiqueta en
español.

| Tabla.campo | Valores | Fuente en la propuesta |
|---|---|---|
| `USUARIO.rol` | `estudiante`, `administradora`, `lector_institucional` | RNF03: *"control de acceso por roles (estudiante, administradora, lector institucional)"*. `lector_institucional` se reserva para la Fase 2 (panel institucional, Sección 3.3) y no se usa en el MVP. |
| `INSTITUTO.gestion` | `privada`, `estatal` | Sección 2.5 (*"institutos terciarios de gestión privada… de gestión estatal"*) y Sección 16. |
| `CARRERA.estado` | `borrador`, `publicada`, `dada_de_baja` | Sección 5.1: *"Ningún dato se publica sin que una administradora lo haya revisado"* (`borrador` → `publicada`). Sección 5.3.4: *"bajas de carreras"*. La leyenda *"Información pendiente de actualización"* (RF18) **no** es un estado: se calcula a partir de `verificado_en` (más de 6 meses). |
| `OFERTA_SEDE.modalidad` | `presencial`, `semipresencial`, `a_distancia` | Sección 3.2 (filtro por modalidad). Valores habituales de la oferta terciaria argentina. |
| `CONVENIO.tipo` | `informacion`, `captacion`, `piloto` | Sección 14: *"Acuerdos con institutos (información, captación o piloto)"*. Sección 2.5. Un convenio `piloto` (MVP, sin costo) incluye información y recepción de leads (Sección 3.1). |
| `CONVENIO.estado` | `vigente`, `vencido`, `rescindido` | RF19: *"gestionar convenios (tipo, contacto, vigencia)"*. Solo un convenio `vigente` de tipo `captacion` o `piloto` habilita leads (CU08, paso 2). |
| `LEAD.estado` | `pendiente`, `enviado`, `error_envio`, `revocado` | CU08: *"Lead registrado en estado 'enviado'"*; flujo 5a: *"Falla el envío: el sistema reintenta y avisa a la administradora"* (`error_envio`); CU09/RF12: revocación del consentimiento (`revocado`, junto con `revocado_en`). Los estados `contactado`, `preinscripto` e `inscripto` (Sección 2.5) son de la Fase 2 (seguimiento de leads) y no se incluyen. |
| `TEST_RESULTADO.estado` *(extensión C4)* | `en_curso`, `completo` | CU05, flujo 3a. |
| `TEST_PREGUNTA.dimension` *(char)* | `R`, `I`, `A`, `S`, `E`, `C` | Modelo RIASEC de Holland (Sección 4): Realista, Investigador, Artístico, Social, Emprendedor, Convencional. |
| `AREA_ESTUDIO.codigo_riasec` *(string)* | Combinación de 1 a 3 letras RIASEC, ej. `IR`, `SAE` | Sección 14: *"vinculada a las dimensiones RIASEC para las recomendaciones del test"*. |
| `EVENTO_USO.tipo` | `busqueda`, `vista_carrera`, `favorito`, `solicitud_informacion` | RF13: *"registrar eventos de uso (vistas, favoritos, solicitudes)"*. CU03, postcondición: *"evento de búsqueda anónimo"* (`usuario_id` y `carrera_id` en NULL). |
| `FUENTE_DATO.tipo` | `institucion_convenio`, `datos_abiertos`, `sitio_web_oficial`, `otro_canal_oficial` | Sección 5.2, en orden de prioridad del 1 al 4. Ante una contradicción prevalece la fuente de mayor prioridad. |
| `MONITOR_FUENTE.estado` | `activo`, `pausado`, `con_error`, `excluido` | Sección 5.3.6: *"si el monitoreo de un sitio falla… se notifica al equipo"* (`con_error`). Sección 5.3: *"atiende cualquier pedido de exclusión de la institución"* (`excluido`). |
| `ALERTA_CAMBIO.estado` | `pendiente`, `revisada`, `descartada`, `error_fuente` | CU13: paso 5 *"marca la alerta como revisada"*, flujo 3a *"descarta la alerta con un motivo"*, flujo 3b *"la alerta queda como 'error de fuente'"*. |
| `ALERTA_CAMBIO.prioridad` *(extensión C6)* | `alta`, `media`, `baja` | Sección 5.3.4 y CU13, paso 1. |

---

## Resumen de cambios respecto del DER original

| Tabla | Cambio | Decisión |
|---|---|---|
| `USUARIO` | `firebase_uid` → `google_sub` | A |
| `USUARIO_AREA_INTERES` | Tabla nueva (N:M) | C1 |
| `INSTITUTO` | + `email_contacto`, `telefono`, `redes_sociales` | C2 |
| `OFERTA_SEDE`, `FAVORITO`, `TEST_RESPUESTA` | `id` propio + `UNIQUE` sobre el par original | B |
| `TEST_RESULTADO` | + `respuestas_abiertas`, `devolucion_ia`, `estado` | C3, C4 |
| `CARRERA_EMBEDDING` | Tabla nueva (pgvector) | C5 |
| `ALERTA_CAMBIO` | + `prioridad`, `motivo_descarte` | C6 |

Implementación: `backend/apps/*/models.py`, migraciones `0001_initial` (y
`catalogo/0002_initial`). La migración de `vocacional` crea la extensión
`vector` de PostgreSQL antes de la tabla `carrera_embedding`.
