# Ingesta automática del catálogo

Carga institutos, sedes y carreras sin hacerlo a mano. **Nada se publica
solo**: las carreras nuevas quedan en `borrador` y se revisan en `/admin/`.
Ver también `docs/decisiones/03-ingesta-automatica.md`.

## Comandos (desde `backend/`, con el entorno virtual activado)

| Comando | Qué hace |
|---|---|
| `importar_padron_cue <archivo>` | Institutos + sedes + localidades de Nivel Superior No Universitario desde el padrón oficial |
| `raspar_carreras_institutos` | Recorre el `sitio_web` de cada instituto y crea las carreras detectadas como borrador |
| `raspar_catalogos` | Lee catálogos oficiales centralizados y concilia sus institutos con la base |

Todos aceptan `--simular` (muestra qué haría sin guardar nada) y `--help`.

## Orden recomendado

```powershell
# 1. Padrón: simular primero, después cargar
python manage.py importar_padron_cue C:\ruta\padron.xlsx --simular
python manage.py importar_padron_cue C:\ruta\padron.xlsx --inferir-web --fecha 2026-09-07

# 2. Carreras desde los sitios de los institutos (probar con pocos)
python manage.py raspar_carreras_institutos --simular --limite 5
python manage.py raspar_carreras_institutos

# 3. Conciliación con el catálogo oficial de profesorados de CABA
python manage.py raspar_catalogos --catalogo caba-profesorados
```

## Arquitectura

```
ingesta/
├── normalizacion.py      textos, partidos del GBA, correos, teléfonos
├── padron.py             lectura del XLSX/CSV oficial y filtro SNU
├── importador.py         alta de Instituto/Sede/Localidad + auditoría
└── scraping/
    ├── cliente.py        ClienteEtico: robots.txt, User-Agent, demora
    ├── modelos.py        CarreraDetectada, EntradaCatalogo
    ├── guardado.py       carreras borrador + FuenteDato + auditoría
    ├── extractores/      cómo leer un sitio (genérico; se pueden sumar)
    └── catalogos/        adaptadores de catálogos oficiales
```

- **Agregar un extractor** (por ejemplo, para una plataforma de sitios que
  usan muchos institutos): heredar de `extractores.base.Extractor` y
  sumarlo a `EXTRACTORES` antes del genérico.
- **Agregar un catálogo oficial:** heredar de `catalogos.base.CatalogoOficial`
  y sumarlo a `CATALOGOS`. Si el catálogo nombra carreras, cada
  `EntradaCatalogo` con `carrera` se guarda como borrador.

## Límites conocidos

- El padrón no trae sitio web. `--inferir-web` lo deduce del dominio del
  correo institucional (ignora gmail, hotmail, abc.gob.ar, bue.edu.ar...).
  Revisarlo en el panel.
- Los sitios armados con JavaScript pueden necesitar `--renderizar`
  (Playwright: `playwright install chromium`).
- Algunos sitios .gob.ar no envían el certificado intermedio. El cliente
  no desactiva la verificación SSL: si el paquete `truststore` está
  instalado, usa los certificados de Windows, que completan la cadena.
- Los sitios cuyo robots.txt prohíbe bots (por ejemplo, la red INFoD
  `*.infd.edu.ar`) no se raspan.
- `PARTIDOS_GBA` sigue la definición del INDEC (24 partidos).
