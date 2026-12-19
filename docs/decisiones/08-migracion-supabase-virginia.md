# 08 — Migración de Supabase a Virginia

**Estado: plan, sin ejecutar (2026-12-19).** Los comandos todavía no se
probaron contra una base real: para eso está la etapa 2 (ensayo), que es
obligatoria antes del corte. La lectura de la base actual (etapa 1, paso 1)
ya está hecha.

| Base actual | Dato (2026-12-19) |
|---|---|
| Plan | Free, sin backups automáticos |
| Región | São Paulo, `sa-east-1`, instancia Nano |
| PostgreSQL | 17.11 |
| Tamaño | 18 MB (el límite del plan es 500 MB) |
| Extensión `vector` | en el esquema `public` |

## Por qué

El backend corre en Render (Virginia) y la base en Supabase (São Paulo).
Cada consulta cruza esa distancia: unos **115 ms por viaje**. Ya se
agruparon las consultas y se sumó caché; lo que queda es distancia.

| Pedido sin sesión | Hoy (mediana) | Estimado después |
|---|---|---|
| `/buscar/` | 672 ms | 200–300 ms |
| Ficha de carrera (web) | 677 ms | 200–300 ms |
| Ficha de instituto (web) | 691 ms | 200–300 ms |
| `api/v1/comunidad/publicaciones/` | 439 ms | 200–300 ms |
| `api/v1/catalogo/inicio/` (en caché) | 199 ms | igual |
| `/terminos/` (no usa la base) | 210 ms | igual |

Los ~200 ms que quedan son el viaje entre Argentina y Virginia: mover la
base no los cambia. Con sesión la mejora es mayor, porque hay más
consultas por pantalla.

## Qué se mueve y qué no

Supabase **no permite cambiar la región** de un proyecto, y su función
«Restore to a new project» es paga y conserva la región. Hay que crear un
proyecto nuevo y pasar los datos con `pg_dump` y `pg_restore`.

- **Se mueve:** el esquema `public` completo. Ahí está todo lo de
  ESTUGUIA, incluidas las fotos de perfil y los adjuntos (se guardan en la
  base, no en Supabase Storage).
- **No hace falta mover:** Auth, Storage, Realtime ni Edge Functions. El
  código no los usa: las cuentas, las sesiones y Google son de Django.
- **No cambia:** la app Android (habla con Render), los dominios, el
  código ni `DJANGO_SECRET_KEY`. Las sesiones iniciadas siguen valiendo.

## Decisiones previas

1. **Datos personales (Ley 25.326).** La base pasaría de Brasil a Estados
   Unidos. Ninguno de los dos figura en el
   [listado de países adecuados de la AAIP][aaip], que ofrece otras
   herramientas para esos casos (consentimiento expreso, cláusulas
   modelo). Render ya procesa los datos en Estados Unidos, así que no es
   un destino nuevo, pero la Política de privacidad hoy no menciona dónde
   se alojan ni a los proveedores. Conviene consultarlo con la dirección
   de la tesis y, si se cambia el texto, actualizar también la app
   (`ui/componentes/Legal.kt`).
2. **Lugar en el plan Free.** Permite dos proyectos activos por persona,
   sumando todas las organizaciones donde sea dueña o administradora (los
   pausados no cuentan). Durante la migración hacen falta los dos. Con
   18 MB, el tamaño no es un problema.
3. **Día y hora.** El sitio queda fuera de servicio durante el corte. La
   duración sale del ensayo. Evitar los lunes a las 09:00 y las 00:10, que
   es cuando corren las tareas programadas.

## Etapa 1 — Preparación (no afecta al sitio)

1. ~~Leer versión, tamaño y extensiones de la base actual.~~ Hecho. Falta
   una sola consulta, en el **SQL Editor de São Paulo**:

   ```sql
   SELECT 'version de vector' AS dato, extversion AS valor
   FROM pg_extension WHERE extname = 'vector'
   UNION ALL
   SELECT 'vistas', count(*)::text FROM pg_views WHERE schemaname = 'public'
   UNION ALL
   SELECT 'politicas', count(*)::text
   FROM pg_policies WHERE schemaname = 'public'
   UNION ALL
   SELECT 'triggers', count(*)::text FROM pg_trigger t
     JOIN pg_class c ON c.oid = t.tgrelid
     WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal;
   ```

   Vistas, políticas y triggers tendrían que dar 0: el código no crea
   ninguno. Si no, hay algo hecho a mano que conviene revisar.
2. Instalar el cliente de **PostgreSQL 17** (17.11 o posterior). Descargar
   el instalador de <https://www.postgresql.org/download/windows/> y marcar
   **solo «Command Line Tools»**: no hace falta un servidor en la PC.
3. **Hacer ya una copia de São Paulo** con `Copiar-Base` (más abajo). El
   plan no tiene backups, así que sirve aunque no se migre.
4. Crear el proyecto nuevo en **East US (North Virginia), `us-east-1`**,
   con **PostgreSQL 17**. Si Supabase solo ofrece una versión mayor, parar
   y revisar el plan; con una menor, no seguir. Guardar la contraseña en un
   gestor, no en el repo.
5. Desactivar la **Data API** del proyecto nuevo: ESTUGUIA no la usa.
6. Crear `vector` en `public`, igual que en São Paulo. Correrlo en el **SQL
   Editor de Virginia**, no activarla desde el panel, que puede ponerla en
   otro esquema:

   ```sql
   CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;
   SELECT n.nspname, e.extversion
   FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace
   WHERE e.extname = 'vector';
   ```

   Tiene que decir `public` y una versión igual o mayor que la de São
   Paulo. Si ya existía en otro esquema, `IF NOT EXISTS` no la mueve:
   correr `ALTER EXTENSION vector SET SCHEMA public;`.
7. Copiar del botón **Connect** de cada proyecto el host y el usuario del
   pooler. No armar el host a mano: el número de `aws-N-…` puede cambiar.

> **No apuntar Render ni correr `migrate` en la base nueva antes de
> restaurar.** Crearía las tablas vacías y la restauración fallaría. Ojo:
> si el servicio tiene *Pre-Deploy Command*, un despliegue corre `migrate`.

### Archivos de trabajo

Crear una carpeta **fuera del repo** con estos tres archivos. `pg_dump`
necesita el pooler de **sesión (puerto 5432)**; el de transacciones (6543)
es solo para Django.

**`migracion.ps1`** (completar los cuatro datos entre `<>`). Las funciones
se niegan a copiar o restaurar si la región no es la esperada.

```powershell
$env:Path = "C:\Program Files\PostgreSQL\17\bin;$env:Path"
$env:PGSSLMODE = "require"
$env:PGCLIENTENCODING = "UTF8"
$VIEJO = "host=aws-<N>-sa-east-1.pooler.supabase.com port=5432 user=postgres.<ref-viejo> dbname=postgres"
$NUEVO = "host=aws-<N>-us-east-1.pooler.supabase.com port=5432 user=postgres.<ref-nuevo> dbname=postgres"

# Pide la clave sin mostrarla ni dejarla en el historial.
function Pedir-Clave($base) {
    $c = Read-Host "Clave de $base" -AsSecureString
    $env:PGPASSWORD = [Net.NetworkCredential]::new("", $c).Password
}

function Revisar($paso) {
    if ($LASTEXITCODE -ne 0) { throw "FALLO: $paso. No seguir." }
}

# São Paulo: solo lee. Deja <nombre>.dump y <nombre>-viejo.txt
function Copiar-Base($nombre) {
    if ($VIEJO -notmatch "sa-east-1") { throw "VIEJO no es Sao Paulo" }
    Pedir-Clave "SAO PAULO"
    $reloj = [Diagnostics.Stopwatch]::StartNew()
    pg_dump --dbname=$VIEJO --format=custom --schema=public `
        --no-owner --no-privileges --file="$nombre.dump"
    Revisar "pg_dump"
    psql -X -q -At -v ON_ERROR_STOP=1 -d $VIEJO -f conteo.sql `
        -o "$nombre-viejo.txt"
    Revisar "conteo de Sao Paulo"
    "Copia lista en $($reloj.Elapsed.TotalSeconds) s"
}

# Virginia: entra todo o no entra nada. Compara con São Paulo.
function Restaurar-Base($nombre) {
    if ($NUEVO -notmatch "us-east-1") { throw "NUEVO no es Virginia" }
    Pedir-Clave "VIRGINIA"
    $reloj = [Diagnostics.Stopwatch]::StartNew()
    pg_restore --dbname=$NUEVO --schema=public --no-owner `
        --no-privileges --single-transaction --exit-on-error "$nombre.dump"
    Revisar "pg_restore"
    psql -X -q -v ON_ERROR_STOP=1 -d $NUEVO -c "ANALYZE"
    Revisar "analyze"
    psql -X -q -At -v ON_ERROR_STOP=1 -d $NUEVO -f conteo.sql `
        -o "$nombre-nuevo.txt"
    Revisar "conteo de Virginia"
    "Restauracion lista en $($reloj.Elapsed.TotalSeconds) s"
    $dif = Compare-Object (Get-Content "$nombre-viejo.txt") `
        (Get-Content "$nombre-nuevo.txt")
    if ($dif) { $dif | Format-Table -AutoSize } else { "BASES IGUALES" }
    Select-String "tablas sin RLS" "$nombre-nuevo.txt" |
        ForEach-Object { $_.Line }
}

# Borra las tablas de Virginia, para repetir la restauración.
function Vaciar-Virginia {
    if ($NUEVO -notmatch "us-east-1") { throw "NUEVO no es Virginia" }
    Pedir-Clave "VIRGINIA"
    psql -X -v ON_ERROR_STOP=1 -d $NUEVO -f vaciar.sql
    Revisar "vaciar"
}
```

**`conteo.sql`**: cantidad de filas y huella del contenido de cada tabla,
para comparar las dos bases.

```sql
SET timezone = 'UTC';
SELECT format(
  'SELECT %L, count(*), coalesce(md5(string_agg(md5(t::text), '''' '
  'ORDER BY md5(t::text))), ''vacia'') FROM public.%I t',
  tablename, tablename)
FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename
\gexec
SELECT 'secuencia ' || sequencename, coalesce(last_value::text, 'sin uso')
FROM pg_sequences WHERE schemaname = 'public' ORDER BY sequencename;
SELECT 'indices', count(*) FROM pg_indexes WHERE schemaname = 'public';
SELECT 'claves foraneas', count(*) FROM pg_constraint
WHERE connamespace = 'public'::regnamespace AND contype = 'f';
SELECT 'tablas sin RLS', count(*) FROM pg_class
WHERE relnamespace = 'public'::regnamespace
  AND relkind IN ('r', 'p') AND NOT relrowsecurity;
```

**`vaciar.sql`**: solo para Virginia, entre el ensayo y el corte. No toca
la extensión `vector`.

```sql
DO $$ DECLARE t text; BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('DROP TABLE IF EXISTS public.%I CASCADE', t);
  END LOOP;
END $$;
```

## Etapa 2 — Ensayo (no afecta al sitio)

El sitio sigue andando con São Paulo. En PowerShell, desde la carpeta de
trabajo:

```powershell
Set-ExecutionPolicy -Scope Process Bypass   # solo para esta terminal
. .\migracion.ps1          # el punto inicial es necesario
Copiar-Base ensayo
Restaurar-Base ensayo
```

- Si algo falla, dice `FALLO` y no hay que seguir. La restauración es una
  sola transacción: si falla, Virginia queda como estaba.
- En el ensayo pueden diferir algunas tablas con movimiento (sesiones,
  eventos de uso), porque el sitio sigue activo. En el corte, no.
- `tablas sin RLS` tiene que dar **0**.
- `ANALYZE` puede avisar que saltea tablas del sistema: es normal.
- Anotar los segundos. Con 18 MB, es probable que el corte dependa más de
  los pasos a mano que de la copia.

**Probar Django contra la base nueva**, en la misma terminal y sin tocar el
`.env` (las variables de la terminal le ganan al archivo):

```powershell
$env:DB_HOST = "aws-<N>-us-east-1.pooler.supabase.com"
$env:DB_PORT = "6543"
$env:DB_USER = "postgres.<ref-nuevo>"
$env:DB_PASSWORD = $env:PGPASSWORD   # la última pedida: la de Virginia
$env:DB_NAME = "postgres"
cd C:\ruta\al\repo\backend
.venv\Scripts\python.exe manage.py migrate --check   # nada pendiente
.venv\Scripts\python.exe manage.py runserver         # entrar, buscar, fichas
```

Si el `.env` define `DATABASE_URL`, esa variable gana: comentarla antes.
Al terminar, **cerrar esa terminal**.

**Vaciar Virginia** para el corte, en una terminal nueva:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
. .\migracion.ps1
Vaciar-Virginia
```

**Se sigue solo si** no hubo fallos, la comparación cierra, Django anda y
la duración es aceptable.

## Etapa 3 — Corte

1. Avisar a Agustina: nadie usa la base desde su PC ni se mergea a `main`.
2. Anotar las variables de base actuales de Render (`DATABASE_URL` o
   `DB_*`), para poder volver atrás.
3. **Suspender** en Render los Cron Jobs y después el Web Service. El
   sitio y la app quedan fuera de servicio.
4. Dejar la base vieja en **solo lectura**, para que nada escriba ahí por
   error (SQL Editor de São Paulo):

   ```sql
   ALTER ROLE postgres SET default_transaction_read_only = on;
   -- Cierra las conexiones que ya estaban abiertas
   SELECT pg_terminate_backend(pid) FROM pg_stat_activity
   WHERE usename = 'postgres' AND pid <> pg_backend_pid();
   ```

   Comprobar desde la PC que una escritura falla:
   `psql -X -d $VIEJO -c "CREATE TABLE public.prueba_ro (id int)"` tiene
   que dar *read-only transaction*. Si no falla, no seguir.
5. Copiar y restaurar, con Virginia ya vacía:

   ```powershell
   Copiar-Base corte
   Restaurar-Base corte
   ```

   Tiene que decir **`BASES IGUALES`** y `tablas sin RLS|0`. Si no, volver
   atrás.
6. Guardar `corte.dump` en un lugar seguro y cifrado: tiene datos
   personales.
7. En Render, cambiar las variables de base **con «Save only»**, en el Web
   Service y en cada Cron Job (o en el Environment Group). Cambian host,
   usuario (`postgres.<ref-nuevo>`) y contraseña. Siguen igual: puerto
   6543, `DB_NAME`, `DB_SSLMODE`, `DB_TRANSACTION_POOLER` y
   `DB_CONN_MAX_AGE`.
8. Reactivar el Web Service y lanzar un **deploy manual**, para asegurar
   que tome las variables nuevas. Si llegara a arrancar con las viejas,
   la base en solo lectura evita que se pierdan datos.

## Etapa 4 — Verificación

Primero, lo que solo lee. Todavía se puede volver atrás sin perder nada:

- [ ] El log del deploy no tiene errores de conexión.
- [ ] `/`, `/buscar/`, una ficha y `/comunidad/` responden 200.
- [ ] En el SQL Editor de Virginia hay conexiones de la app:
      `SELECT count(*) FROM pg_stat_activity WHERE usename = 'postgres';`

Después, lo que escribe (desde acá, la base buena es la de Virginia):

- [ ] Ingresar con correo y con Google, en la web y en la app.
- [ ] Guardar y quitar un favorito; publicar y borrar una consulta.
- [ ] Se ven una foto de perfil y un adjunto anteriores al corte.
- [ ] Hacer el test vocacional completo.
- [ ] Entrar a los paneles del equipo y del instituto.
- [ ] Reactivar los Cron Jobs y probar `vencer_suscripciones` con
      *Trigger Run*.
- [ ] Revisar en Mercado Pago si hubo pagos durante el corte. Al abrir la
      página de planes, el instituto vuelve a consultar sus pagos
      pendientes.

**Medir** y comparar con la tabla del principio (descartar los primeros
pedidos):

```powershell
$url = "https://estuguia.onrender.com/buscar/"
1..15 | ForEach-Object {
  curl.exe -s -o NUL -w "%{http_code} %{time_pretransfer} %{time_starttransfer}\n" $url
}
# Tiempo del pedido = starttransfer - pretransfer
```

## Vuelta atrás

| Momento | Qué hacer | Se pierde |
|---|---|---|
| Etapas 1 y 2 | Nada: el sitio nunca dejó São Paulo | Nada |
| Corte, sin escrituras en Virginia | Quitar el solo lectura, reponer las variables en Render, deploy manual y reactivar | Nada |
| Ya hubo escrituras en Virginia | Preferir arreglar hacia adelante. Si no, copia inversa (de Virginia a São Paulo) con el mismo método | Sin copia inversa, todo lo posterior al corte |

Para quitar el solo lectura en São Paulo:

```sql
BEGIN READ WRITE;
ALTER ROLE postgres RESET default_transaction_read_only;
COMMIT;
```

Después, reiniciar el servicio en Render para que abra conexiones nuevas.

## Etapa 5 — Cierre

1. Actualizar `backend/.env` de Mora y de Agustina, y la PC que tenga
   tareas programadas de Windows.
2. Dejar São Paulo en solo lectura **al menos dos semanas**. En el plan
   Free se pausa solo por falta de uso; se puede reactivar durante un año.
3. Borrarlo recién cuando todo esté verificado y exista una copia guardada.
   Borrar un proyecto elimina también sus backups y **no se deshace**.
4. Eliminar los `.dump` que no hagan falta y cerrar las terminales usadas.
5. Como el plan Free no tiene backups, hacer una copia periódica de
   Virginia (por ejemplo, semanal) y guardarla fuera de la PC, cifrada.
6. Anotar acá la fecha, la duración real y los tiempos medidos.

## Riesgos

| Riesgo | Cómo se evita |
|---|---|
| Escrituras en la base vieja durante el corte | Servicios suspendidos y base en solo lectura |
| `vector` en otro esquema | Control del paso 6 de la etapa 1 |
| Copiar o restaurar en la base equivocada | `migracion.ps1` controla la región |
| Tablas expuestas por la API de Supabase | Data API desactivada y control de RLS en 0 |
| Un despliegue corre `migrate` antes de tiempo | «Save only» y restaurar antes de cambiar Render |
| Una PC sigue usando la base vieja | Solo lectura, y etapa 5 |
| Sin backups automáticos (plan Free) | Copia antes de empezar y copias periódicas |

## Fuentes

Consultadas el 2026-12-19; revisarlas antes de ejecutar.

- Supabase: [cambiar la región][region], [backup y restauración][backup],
  [clonar un proyecto][clonar], [conexiones][conexiones],
  [planes][planes], [pausa de proyectos][pausa]
- Render: [variables de entorno][render-env], [deploys][render-deploys]
- AAIP: [transferencias internacionales][aaip]

[region]: https://supabase.com/docs/guides/troubleshooting/change-project-region-eWJo5Z
[backup]: https://supabase.com/docs/guides/platform/migrating-within-supabase/backup-restore
[clonar]: https://supabase.com/docs/guides/platform/clone-project
[conexiones]: https://supabase.com/docs/guides/database/connecting-to-postgres
[planes]: https://supabase.com/docs/guides/platform/billing-on-supabase
[pausa]: https://supabase.com/docs/guides/platform/free-project-pausing
[render-env]: https://render.com/docs/configure-environment-variables
[render-deploys]: https://render.com/docs/deploys
[aaip]: https://www.argentina.gob.ar/aaip/datospersonales/transferencias-internacionales
