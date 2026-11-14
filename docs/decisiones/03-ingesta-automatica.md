# Decisión 03 — Ajustes al DER para la ingesta automática del catálogo

| | |
|---|---|
| **Estado** | Propuesta por Agustina Miranda (pendiente de revisión de Mora Sanchez en el PR) |
| **Fecha** | 2026-11-14 |
| **Documento base** | Propuesta v3.1 — Secciones 5.2, 5.3, 6, 14 y RF14, RF15 |
| **Alcance** | Fase 1 (MVP) |
| **Migración** | `catalogo/0003_ingesta_cueanexo_y_carrera_borrador` |

## Contexto

La Sección 5.3 prevé una carga inicial desde datos abiertos (*"se importa
el listado base de institutos de CABA y GBA desde datos abiertos"*) y que
el equipo complete las carreras desde los sitios oficiales. Para
automatizar esa carga se agregaron:

- `importar_padron_cue`: importa institutos y sedes del Padrón Oficial de
  Establecimientos Educativos (Ministerio de Capital Humano).
- `raspar_carreras_institutos` y `raspar_catalogos`: detectan carreras en
  sitios oficiales y las guardan **sin publicar**.

El DER tenía dos limitaciones para esto.

## A. `CARRERA.area`, `titulo` y `duracion_anios` opcionales en borrador

| DER | Implementación |
|---|---|
| `area_id` FK obligatoria, `titulo` y `duracion_anios` obligatorios | Opcionales mientras la carrera es `borrador` |

**Motivo.** Un sitio web casi siempre nombra la carrera pero no su
duración ni su título, y nunca su área de estudio (clasificación propia de
ESTUGUIA). Completar esos campos con valores provisorios guardaría datos
inventados. Con los campos opcionales, la carrera detectada entra como
`borrador` y la administradora los completa antes de publicar.

**Garantías.**

- Restricción en la base `carrera_publicada_completa`: una carrera
  `publicada` siempre tiene área, título y duración.
- La acción *Publicar* del panel saltea las carreras incompletas y avisa
  qué les falta. El panel tiene un filtro *"Faltan datos"*.
- La API y la web muestran solo carreras publicadas, así que no cambian
  para el usuario final.

**Impacto para la API (Mora):** en el esquema OpenAPI estos campos pasan a
ser *nullable* en el modelo. Las carreras publicadas siempre los tienen.

## B. `SEDE.cueanexo` e `INSTITUTO.cue` único

| Tabla | Cambio |
|---|---|
| `SEDE` | + `cueanexo` string(9), opcional, único |
| `INSTITUTO` | `cue` único cuando tiene valor (`UniqueConstraint` condicional) |

**Motivo.** En el padrón cada fila es un establecimiento identificado por
su CUE-anexo: CUE del instituto (7 dígitos) + número de anexo (2). Cada
anexo es una sede. Sin guardar ese código, reimportar el padrón solo
podría reconocer una sede por su dirección y crearía duplicados cada vez
que el padrón corrige un domicilio (RNF05, trazabilidad).

## C. Reglas de la ingesta (sin cambios de modelo)

- Nada se publica automáticamente (Sección 5.1): las carreras nuevas son
  `borrador` y los institutos importados no tienen `verificado_en`.
- No se pisan datos cargados: al reimportar solo se completan campos
  vacíos (prioridad de fuentes, Sección 5.2).
- Todo alta queda en `AUDITORIA` con su `FUENTE_DATO` y `admin` vacío
  (proceso automático).
- El scraping respeta robots.txt (si responde 401/403 se asume que no
  permite bots), se identifica como `ESTUGUIA-bot`, espera entre pedidos
  al mismo sitio y nunca desactiva la verificación SSL (RNF12).
