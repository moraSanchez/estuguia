# 07 — API REST para la app Android (paridad con la web)

La app Android tiene que hacer lo mismo que la web para estudiantes:
mismas pantallas, flujos, textos y reglas. Para eso la API
`/api/v1/` creció entre los Bloques 3 y 8 de la rama `agus`. Desde el
Bloque 10 suma el panel del equipo en `/api/v1/admin/`.

`backend/apps/api/` es de Mora según `CLAUDE.md`. Mora autorizó que estos
cambios se hicieran desde `agus`; este registro los junta para revisarlos
en el PR `agus` → `main`.

**Ampliación (2026-12-15).** Mora autorizó a Agustina a seguir trabajando
desde `agus` sobre `backend/apps/api/`, `backend/apps/web/` y `mobile/`
para el panel del equipo (Bloques 10 a 20), incluidos los endpoints de
`/api/v1/admin/`. El contrato completo está en
`docs/api/openapi.yaml`.

**La app requiere cuenta (2026-12-20).** Sin sesión, la app solo muestra
el login, el registro y sus pasos; se quitó «Explorar sin cuenta». La web
y la API siguen dejando ver el catálogo y la comunidad sin sesión.

## Alcance

- **En la app:** todo lo que ve una estudiante en la web con sesión y,
  desde el Bloque 10, el panel del equipo (en etapas, ver «Panel del
  equipo»).
- **Solo en la web:** el panel institucional, los planes con Mercado Pago
  y la página que usa el instituto para responder una consulta.
- **Fuera de alcance:** la gestión de usuarios, que tampoco existe en el
  panel de la web.
- **Enlaces de los correos** (activar la cuenta y restablecer la
  contraseña): abren la página de la web en el navegador, sin App Links.
  Después la persona inicia sesión en la app.
- **Términos y Política de privacidad:** se leen en una ventana dentro de
  la app (`ui/componentes/Legal.kt`). El texto es el de
  `templates/web/terminos.html` y `privacidad.html`: si cambia uno, hay
  que cambiar el otro.
- **Correos a los institutos:** con `LEADS_ENVIO_SIMULADO=True` (valor por
  defecto) no sale ninguno. La solicitud queda «enviada», la API responde
  `envio_simulado: true` y la app muestra la confirmación de siempre. Para
  mandarlos de verdad hay que ponerlo en `False`.

## Reglas que se mantienen

- Las vistas de `apps/api/` no consultan el ORM ni tienen reglas de
  negocio: llaman a los `selectors.py` y `services.py` de cada app, igual
  que `apps/web/`. Lo que faltaba se agregó en las apps de agus
  (`catalogo`, `comunidad`, `interacciones` y `vocacional`), y en
  `cuentas` solo se reutilizaron los servicios existentes.
- Los mensajes que devuelve la API (`detail` y errores por campo) son los
  mismos textos que muestra la web, para que la app los muestre tal cual.
- Cada endpoint tiene sus pruebas en `apps/api/tests/`.

## Endpoints nuevos

| Bloque | Ruta (`/api/v1/…`) | Para qué |
|---|---|---|
| 3 | `catalogo/inicio/` | Inicio: burbujas de carreras, total publicado, áreas con carreras destacadas y popularidad |
| 3 | `catalogo/filtros/` | Opciones del buscador: zonas, modalidades, duraciones, turnos, gestión y áreas con cantidad |
| 3 | `catalogo/tendencias/` | Carreras en tendencia por zona |
| 3 | `catalogo/carreras/{id}/favorito/` | Guardar o quitar de favoritos desde la ficha |
| 3 | `catalogo/carreras/{id}/solicitar-informacion/` | Solicitud de información (lead) con consentimiento |
| 4 | `cuenta/favoritos/`, `cuenta/favoritos/{carrera_id}/` | Mis favoritos |
| 4 | `cuenta/solicitudes/`, `cuenta/solicitudes/{id}/revocar/` | Solicitudes de información y revocación del permiso |
| 4 | `cuenta/consultas/`, `…/{id}/`, `…/{id}/mensajes/`, `…/{id}/cerrar/` | Mis consultas: hilo con el instituto, no leídas y cierre |
| 5 | `test/cuestionario/` | Bloques RIASEC, preguntas abiertas y límite diario de IA |
| 5 | `test/resultado/` | Responder el test (con sesión) |
| 5 | `test/resultados/`, `…/{id}/`, `…/{id}/regenerar/` | Historial, ver, borrar y regenerar un resultado guardado |
| 6 | `perfil/opciones/` | Zonas, rangos de edad y áreas para el formulario del perfil |
| 6 | `perfil/foto/` | Subir, ver y quitar la foto de perfil |
| 6 | `perfil/mis-datos/` | Descargar mis datos (Ley 25.326) |
| 6 | `perfil/eliminar-cuenta/` | Eliminar la cuenta |
| 7 | `comunidad/opciones/` | Categorías, órdenes, relaciones e institutos para reseñar |
| 7 | `comunidad/publicaciones/` | Listar (10 por página, búsqueda, categoría y orden) y publicar consultas o reseñas |
| 7 | `comunidad/autores/{id}/foto/` | Foto de perfil del autor (`autor_foto` en publicaciones y respuestas) |
| 7 | `comunidad/publicaciones/{id}/voto/`, `…/respuestas/`, `…/denuncia/` | Votar, responder y denunciar |
| 7 | `comunidad/notificaciones/`, `…/sin-leer/` | Respuestas a publicaciones propias (20 por página) y cuántas faltan leer. `perfil/` trae la cantidad en `comunidad_sin_leer`, y `comunidad/publicaciones/?publicacion=<id>` abre una sola |
| 7 | `comunidad/notificaciones/{id}/leida/`, `…/leidas/` | Marcar una (y las otras de esa publicación) o todas como leídas. Las ajenas dan 404 |
| 8 | `auth/activacion/reenviar/` | Reenviar el correo de activación (60 s de espera, 5 por hora) |

## Panel del equipo (`/api/v1/admin/`)

| Bloque | Ruta (`/api/v1/admin/…`) | Permiso | Para qué |
|---|---|---|---|
| 10 | `resumen/` | `EsEquipo` | Contadores de las tarjetas: catálogo, alertas y moderación |
| 11 | `moderacion/` | `EsEquipo` | La pestaña Moderación: contadores, publicaciones por filtro (15 por página) y respuestas en moderación |
| 11 | `moderacion/publicaciones/{id}/` | `EsEquipo` | `{accion}`: publicar, rechazar, ocultar, desestimar las denuncias o eliminar |
| 11 | `moderacion/respuestas/{id}/` | `EsEquipo` | `{accion}`: publicar, rechazar o eliminar |
| 12 | `catalogo/` | `EsEquipo` | La pestaña Catálogo: contadores y carreras en borrador o publicadas, con filtros, búsqueda y orden (25 por página) |
| 12 | `catalogo/publicar/` | `EsEquipo` | `{carreras: [ids]}`: publica las completas, las verifica hoy y avisa cuáles no se publicaron |
| 13 | `carreras/opciones/` | `EsEquipo` | Las listas del editor: áreas, fuentes, tipos de fuente y modalidades |
| 13 | `carreras/{id}/` | `EsEquipo` | `GET`: datos y fuente de la carrera. `PATCH`: guardar y, con `publicar`, también publicar |
| 13 | `carreras/{id}/baja/` | `EsEquipo` | Dar de baja la carrera (no se borra) |
| 14 | `carreras/{id}/` | `EsEquipo` | Suma `sedes`, `ofertas` y `periodos`; el `PATCH` acepta las dos últimas |
| 15 | `monitoreo/` | `EsEquipo` | La pestaña Monitoreo: contadores, última corrida y alertas de cambio por filtro (15 por página) |
| 15 | `monitoreo/alertas/{id}/` | `EsEquipo` | `{accion, motivo}`: marcar revisada o descartar (con motivo obligatorio) |
| 16 | `monitoreo/fuentes/` | `EsEquipo` | Las fuentes vigiladas por estado (25 por página) |
| 16 | `monitoreo/fuentes/{id}/chequear/` | `EsEquipo` | «Chequear ahora»: consulta el sitio en el momento |
| 16 | `monitoreo/fuentes/importar/` | `EsEquipo` | Agrega los sitios de institutos que todavía no se vigilan |
| 17 | `leads/` | `EsEquipo` + `PuedeVerLeads` | Las solicitudes de información, con estado, búsqueda y orden (25 por página) |
| 17 | `leads/{id}/` | `EsEquipo` + `PuedeVerLeads` | La auditoría de una solicitud: hitos e historial, sin el texto de los mensajes |
| 17 | `leads/reenviar/` | `EsEquipo` + `PuedeVerLeads` | `{leads: [ids]}`: reenvía las pendientes o con error de envío |
| 18 | `institutos/`, `convenios/` | `EsEquipo` + `PermisoDeModelo` | `GET`: la lista, con los filtros y la búsqueda del admin (25 por página). `POST`: agregar |
| 18 | `institutos/opciones/`, `convenios/opciones/` | `EsEquipo` + `PermisoDeModelo` | Las listas de cada editor |
| 18 | `institutos/{id}/`, `convenios/{id}/` | `EsEquipo` + `PermisoDeModelo` | `GET`: los datos para editar (el instituto, con sus sedes). `PATCH`: guardar |
| 19 | `carreras/` | `EsEquipo` + `PermisoDeModelo` | `POST`: agregar una carrera en borrador, con instituto, nombre y fuente |

**`EsEquipo`** (`apps/api/permisos.py`) aplica la misma regla que
`/panel/`: cuenta activa con `is_staff` o `is_superuser`. El `rol` por sí
solo no da acceso. Es la misma que `es_equipo` de la web, y
una prueba compara las dos. Sin sesión responde 401 y, con otra cuenta, 403 con el texto de la
web. Se valida en cada pedido, así que quitar el acceso vale aunque el
token siga vigente.

**Moderación** (Bloque 11). Las acciones y sus mensajes están en
`comunidad/services.py` (`moderar`) y la lista en `comunidad/selectors.py`
(`pagina_moderacion`); antes vivían en la vista de la web. Ahora la web y
la app llaman a las mismas funciones. El servidor también le dice a la app
qué botones mostrar (`acciones`), y una prueba los compara con los de la
página. Igual que en la web, el equipo ve el correo del autor y solo
«Eliminar» pide confirmación. Si el elemento ya no existe, responde 404
con «Ese elemento ya no existe.».

**Revisión del catálogo** (Bloque 12). La lista está en
`catalogo/selectors.py` (`pagina_revision`) y la publicación, con sus
mensajes, en `catalogo/services.py` (`publicar_desde_panel`); la web y la
app llaman a las mismas funciones. Las carreras incompletas no se publican
aunque se pidan, las dadas de baja se ignoran y todo queda auditado. El
servidor manda el botón de cada carrera (`accion`) y una prueba lo compara
con la página.

**Editor de carreras** (Bloques 13 y 14). Las reglas y los
mensajes de error están en `catalogo/forms.py` (`CarreraEditorForm`); el
formulario de la web hereda de ahí y solo agrega los estilos. El guardado,
antes en la vista, es `guardar_desde_editor` en `catalogo/services.py`:
guarda, publica y audita en una sola transacción. En el `PATCH`, lo que no
se manda no cambia, y los errores vuelven por campo con los textos de la
web (una prueba los compara).

En `ofertas` y `periodos` van solo las filas nuevas (sin `id`), cambiadas
o a quitar (`quitar`): las demás no se tocan, para no pisar lo que otra
persona cambie en la web. Usan los formsets de la web, que también
pasaron a `catalogo/forms.py`. Sus errores vuelven como
`{non_field_errors, filas}`, con las filas en el orden en que se mandaron.
Una sede repetida ahora da un error en su fila, también en la web; antes,
intercambiar dos sedes terminaba en un error de la base.

**Monitoreo** (Bloque 15). La bandeja está en `monitoreo/selectors.py`
(`pagina_alertas`) y las acciones, con sus mensajes, en
`monitoreo/services.py` (`cerrar_desde_panel`); antes vivían en la vista de
la web. Cerrar una alerta nunca modifica el catálogo. Si otra persona ya la
cerró, responde 200 con nivel `aviso` y no cambia nada. `moderacion/` suma
`alertas`, para el contador de la pestaña.

**Fuentes del monitoreo** (Bloque 16). También pasaron de la vista de la
web a `monitoreo/`: la lista (`pagina_fuentes`), «Chequear ahora»
(`chequear_desde_panel`) e «Importar sitios» (`importar_desde_panel`).
Chequear usa el mismo cliente que el scraping (robots.txt, demora y
User-Agent propio) y, si hay cambios, solo crea una alerta. Como espera al
sitio, la app le da hasta 90 s. Si el sitio no responde, devuelve 200 con
nivel `aviso`; si la fuente no existe o está excluida, 404. Importar no
consulta los sitios.

**Solicitudes de información** (Bloque 17). En la web no están en
`/panel/` sino en el Django Admin, así que la app replica esa pantalla. La
lista y la auditoría están en `interacciones/auditoria.py` y el reenvío en
`interacciones/services.py` (`reenviar_leads`); el admin usa las mismas
funciones. Como son datos personales, `PuedeVerLeads` exige además el
permiso de Django `interacciones.view_lead` (o `change_lead`), igual que el
admin; sin él, 403. El texto de los mensajes nunca se manda y, si la
persona revocó su consentimiento, tampoco su nombre ni su correo
(Ley 25.326). Por eso la app tampoco encuentra esas solicitudes buscando
por correo. Reenviar manda correos a los institutos: la app pide
confirmación.

**Institutos y convenios** (Bloque 18). También están solo en el Django
Admin. Se hicieron juntos, aunque el plan los separaba en dos bloques.
`PermisoDeModelo` exige, además de ser del equipo, el permiso de Django de
cada acción (`view`, `add` o `change`); las sedes tienen los suyos. Las reglas están en `catalogo/forms.py` y las escrituras en
`catalogo/services.py`:

- Guardar un instituto o sus sedes pide siempre la fuente del cambio, que
  queda en la auditoría. La app manda solo lo que cambió.
- Un CUE repetido ahora da un error en su campo, también en el admin.
- No se borran desde la app ni desde la API, solo en el Django Admin:
  borrar un instituto también borra sus carreras y no se puede deshacer.

En la app, las redes sociales se escriben una por línea en lugar de en
JSON, y de la verificación se elige solo el día. Las localidades nuevas se
siguen cargando en el admin.

**Cierre** (Bloque 19). `apps/api/tests/test_permisos.py` recorre todas
las rutas de la API: sin sesión responden 401, salvo las públicas de su
lista, y las de `admin/` responden 403 a una estudiante. En la app:

- La sesión se cierra solo si el servidor rechaza el token (400 o 401).
  Antes también la cerraba un error del servidor (5xx).
- Al vencer la sesión, el ingreso muestra un aviso.
- La barra superior, la escala del test y los contadores crecen con el
  tamaño de letra del teléfono.

«Nueva carrera» está en la pestaña Catálogo para quien tiene el permiso
`add_carrera`. Pide instituto, nombre y fuente, la agrega en borrador y
abre el editor, donde se completa y se publica con las reglas de siempre.

Siguen solo en el Django Admin, por decisión del equipo: borrar
institutos y convenios, y la consulta de pagos, auditoría, fuentes de
datos, áreas, localidades y accesos.

## Endpoints que cambiaron

- **`catalogo/carreras/` y `catalogo/institutos/`** (Bloque 3): más
  filtros (varios valores por filtro), los 6 órdenes de la web, páginas
  de 12 e insignias de popularidad. Las fichas suman `es_favorita`, si el
  instituto acepta solicitudes, si ya se pidió información y los
  interesados (solo si superan el umbral mínimo, RF13).
- **`perfil/`** (Bloque 6): suma la foto, el nombre visible, el rango de
  edad y las consultas sin leer.
- **`auth/registro/`** (Bloque 8): igual que la web, deja la cuenta
  pendiente hasta confirmar el correo (`verificar_correo=True`). Responde
  201 `{pendiente, email, espera_segundos, validez_horas}` en lugar de
  los tokens. Si el correo ya está pendiente, responde 400 con
  `code: "cuenta_pendiente"`.
- **`auth/login/`** (Bloque 8): con una cuenta pendiente y la contraseña
  correcta responde 403 `{detail, code: "cuenta_pendiente", email}`. Con
  datos incorrectos, 401 con el mensaje de la web («El email o la
  contraseña no son válidos…»).
- **`auth/login/` y `auth/google/`** (Bloque 10): `usuario` suma
  `es_equipo`, para mostrar la pestaña Admin apenas se ingresa.
- **`auth/contrasena/recuperar/`** (Bloque 8): el mensaje de respuesta es
  el de la web.

## Decisiones

1. **Test vocacional con cuenta.** Desde el 2026-12-20 el test requiere
   sesión en la web y en la app; sin sesión la API responde 401. Se
   quitaron el resultado de invitadas, su `ficha` firmada,
   `test/resultado/regenerar/` y el encabezado `X-Dispositivo`. El
   límite diario de IA se cuenta por cuenta.
2. **User-Agent propio.** La app se identifica como
   `EstuGuiaAndroid/<versión>`. El `okhttp/x` por defecto está en la
   lista de bots de las estadísticas, y sin este cambio las búsquedas y
   las vistas de la app no se contarían.
3. **Google en la app.** Usa Credential Manager y manda el `id_token` a
   `auth/google/`, que ya existía. El `id_token` se pide para el client
   ID *web* (`GOOGLE_OAUTH_CLIENT_IDS`), que es el que valida el backend.
   Si la cuenta es nueva, la app pide las mismas declaraciones que la web
   («Un paso más»: mayor de 18 y Términos).
4. **«Mantener sesión iniciada».** Marcada, la sesión se guarda en el
   teléfono. Desmarcada, queda solo en memoria hasta cerrar la app.
5. **Comunidad.** El autor se muestra con el alias («Nombre I.»), nunca
   con el nombre completo ni el correo, igual que en la web.
6. **Pestaña Admin.** La ve solo el equipo, como el menú móvil de la web.
   Al ingresar, el equipo va a Inicio, como cualquier usuaria (en la web,
   en cambio, va al panel); si pidió ingresar desde otra página (por
   ejemplo, una ficha), vuelve a ella. Ocultar la pestaña es una
   comodidad: el control real es el permiso del servidor.
