# Decisión 02 — Registro de la aceptación de los Términos y Condiciones

| | |
|---|---|
| **Estado** | Propuesta por Mora Sanchez — pendiente de revisión de Agustina Miranda |
| **Fecha** | 2026-11-13 |
| **Documento base** | Propuesta de Proyecto ESTUGUIA v3.x — Sección 14 (DER), RF01, Sección 6.5 |
| **Continúa** | [`01-extensiones-der.md`](01-extensiones-der.md) (numeración de extensiones C1–C6) |
| **Alcance** | Fase 1 (MVP) |

## Contexto

La RF01 dice: *"El sistema debe permitir registrarse con correo y contraseña
o con cuenta de Google, exigiendo la declaración de mayoría de edad y la
aceptación de los Términos y Condiciones"*. La Sección 6.5 agrega que el
usuario *"declara tener 18 años cumplidos y acepta los Términos y
Condiciones"* y que el tratamiento de datos se ajusta a la Ley 25.326.

El DER guarda la declaración de edad (`USUARIO.declara_mayor_18`), pero no
tiene dónde registrar que la persona aceptó los Términos y Condiciones.

## C7. Fecha de aceptación de los Términos y Condiciones — RF01, Sección 6.5

**Nuevo campo en `USUARIO`.**

| Campo | Tipo | Nota |
|---|---|---|
| `acepta_terminos_en` | datetime, opcional (NULL) | Momento en que aceptó los T&C. `NULL` = no los aceptó |

**Por qué una fecha y no un booleano.** La fecha cumple las dos funciones:
indica *si* aceptó (`NOT NULL`) y *cuándo*, que es lo que sirve como
constancia ante un reclamo (Ley 25.326) y permite, si los T&C cambian,
saber quién aceptó una versión anterior y pedirle que acepte la nueva.

**Por qué es opcional.** Las cuentas creadas desde el panel o por comandos
(por ejemplo, administradoras) pueden no haber pasado por el registro. Para
las cuentas de estudiantes la API lo exige siempre (ver reglas abajo).

**Fuera de alcance por ahora.** No se guarda la *versión* de los T&C
aceptada. Si en el MVP los T&C cambian, se agrega un campo
`terminos_version` en una decisión nueva.

## Reglas implementadas

1. **Registro con correo** (`POST /api/v1/auth/registro/`): `declara_mayor_18`
   y `acepta_terminos` deben ser `true`; si no, responde 400 y no crea la
   cuenta. Se guarda `acepta_terminos_en = ahora`.
2. **Google** (`POST /api/v1/auth/google/`):
   - Si la cuenta **no existe**, se exigen las dos declaraciones. Si faltan,
     responde 400 con `code: "faltan_declaraciones"` para que la app o la
     web muestre el formulario y reintente con el mismo ID token.
   - Si la cuenta **ya existe** (por `google_sub` o por correo verificado),
     entra sin volver a pedirlas. Si todavía no había aceptado los T&C y los
     envía, se registra la fecha.
3. **Superusuarias** (`createsuperuser`): se crean con `declara_mayor_18 =
   true` y `acepta_terminos_en = ahora`.

## Impacto

| Tabla | Cambio | Decisión |
|---|---|---|
| `USUARIO` | + `acepta_terminos_en` | C7 |

Implementación: `backend/apps/cuentas/models.py`, migración
`cuentas/0002_usuario_acepta_terminos_en`. Reglas de registro:
`backend/apps/cuentas/servicios.py`.
