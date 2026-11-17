# Decisión 05 — Estadísticas, popularidad y panel institucional

| | |
|---|---|
| **Estado** | Propuesta por Mora Sanchez (pendiente de revisión de Agustina Miranda en el PR) |
| **Fecha** | 2026-11-16 |
| **Documento base** | Propuesta v3.0 — Sección 3.3, Sección 6.5, Sección 14 y RF09, RF10, RF13, RF25 (CU04, CU08, CU22), RNF03, RNF04 |
| **Alcance** | RF13 (Fase 1) y panel institucional de solo lectura (Fase 2, adelantado) |
| **Migraciones** | `estadisticas/0002_popularidad_y_acceso_institucional`, `cuentas/0004_usuario_rango_etario` |

## Contexto

La Sección 3.3 pide indicadores de interés para estudiantes ("Más
guardadas esta semana", "Carreras en tendencia en tu zona", cantidad de
interesados) y un panel de solo lectura para institutos con convenio, con
dos reglas:

- *"Se cuentan visitas únicas por usuario y día, con detección de
  comportamiento automatizado."*
- *"Todo dato de terceros se muestra agregado y solo si supera un umbral
  mínimo de usuarios (por ejemplo, 10)."*

El DER tenía `EVENTO_USO (usuario, carrera, tipo, fecha)`, insuficiente
para deduplicar visitantes sin sesión y para agrupar por instituto.

## A. `EVENTO_USO`: instituto, día y visitante seudónimo

| DER | Implementación |
|---|---|
| `usuario_id`, `carrera_id`, `tipo`, `fecha` | + `instituto_id`, `dia`, `visitante`; tipo nuevo `vista_instituto` |

- `visitante`: HMAC-SHA256 (con `SECRET_KEY`) del id del usuario o, sin
  sesión, de *día + IP + navegador*. **No se guarda la IP** y la huella
  anónima cambia cada día, así que no permite seguir a una persona.
- Restricciones únicas condicionales en la base: una `vista_carrera` o un
  `favorito` por visitante, carrera y día; una `vista_instituto` por
  visitante, instituto y día.
- No se cuentan: User-Agent vacío o de bots y herramientas, precargas
  (`Sec-Purpose: prefetch`), pedidos que no son GET, el equipo ni los
  lectores institucionales.
- Detrás del proxy de Render se usa la IP que agrega el proxy
  (`ESTADISTICAS_PROXIES_CONFIABLES = 1`), no la que puede inventar el
  cliente.

## B. Umbral mínimo de privacidad

`ESTADISTICAS_UMBRAL_MINIMO` (10 por defecto, configurable por entorno):

- Indicadores para estudiantes: un ranking o una cifra aparece solo si
  la carrera supera el umbral de personas distintas.
- Panel institucional: el perfil de interesados se muestra solo si el
  total supera el umbral, y cada grupo (rango etario o zona) con menos
  personas que el umbral se suma a "Otros".
- La comparación con el promedio de la zona y el área usa solo carreras
  de otros institutos y se muestra si hay al menos 3 institutos, para que
  no se pueda deducir el dato de un competidor.

La aclaración *"Este indicador refleja el interés de los usuarios en la
plataforma, no la calidad académica"* se sacó de la interfaz a pedido del
equipo (2026-11-16) y se mantiene solo en el reporte CSV.

## C. `USUARIO.rango_etario` opcional

Para el perfil por edad del panel institucional. Por minimización de
datos (Ley 25.326) se guarda un rango (18–20, 21–24, 25–29, 30–39, 40+) y
no la fecha de nacimiento; es opcional y nunca se muestra por usuario.

## D. `ACCESO_INSTITUCIONAL` (entidad nueva)

| Campo | Descripción |
|---|---|
| `usuario_id` | Cuenta nominal con rol `lector_institucional` (uno a uno) |
| `instituto_id` | Instituto que puede ver |
| `convenio_id` | Convenio al que está asociada (opcional) |
| `activo`, `creado_en` | Alta y baja del acceso |

La crea el equipo a pedido del instituto (*"cuentas individuales y
nominales… con rol de solo lectura"*). Validación: la cuenta debe tener el
rol de lector y no puede ser staff ni superusuario, así que nunca entra al
panel del equipo ni al admin. El panel `/panel/instituto/` solo tiene
vistas GET.

## E. Favoritos y solicitudes de información

Se implementaron RF09 y RF10 en el sitio, que eran necesarios para
alimentar los indicadores:

- Guardar y quitar carreras, y la página "Mis favoritos".
- "Solicitar información" solo para institutos con convenio **vigente**
  de captación o piloto (`Convenio.TIPOS_CON_LEADS`), con casilla de
  consentimiento expreso. El lead queda **pendiente de envío**: el envío
  por correo al contacto del instituto queda para una tarea aparte.
- Revocación del consentimiento desde "Mis favoritos" (`revocado_en`).

## Pendiente

- Consolidar los eventos con una tarea programada (Sección 3.3). En el
  MVP los indicadores se calculan al vuelo con índices por tipo y día.
- Registrar el evento de búsqueda anónima (postcondición de CU03).
- Envío del lead por correo.
