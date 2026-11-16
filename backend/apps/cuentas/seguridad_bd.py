"""Row Level Security (RLS) en el esquema ``public`` de Supabase.

Supabase publica las tablas de ``public`` en su API REST (PostgREST) con
los roles ``anon`` y ``authenticated``. ESTUGUIA no usa esa API: todo pasa
por Django, que se conecta con el rol dueño de las tablas. Por eso se activa
RLS *sin políticas*: la API de Supabase no puede leer ni escribir nada, y
Django sigue funcionando porque el dueño de la tabla no está sujeto a RLS
(no se usa ``FORCE ROW LEVEL SECURITY``).

Se aplica:
- con ``python manage.py activar_rls``, y
- después de cada ``migrate`` (señal ``post_migrate``), para que las tablas
  nuevas queden protegidas sin acordarse de hacerlo a mano.
"""
from django.db import connections

TABLAS_SIN_RLS = """
    SELECT c.relname
    FROM pg_class c
    WHERE c.relnamespace = 'public'::regnamespace
      AND c.relkind IN ('r', 'p')
      AND NOT c.relrowsecurity
    ORDER BY c.relname
"""


def activar_rls(using="default"):
    """Activa RLS en las tablas de ``public`` que no lo tienen.

    Devuelve la lista de tablas modificadas. En bases que no son
    PostgreSQL no hace nada.
    """
    conexion = connections[using]
    if conexion.vendor != "postgresql":
        return []
    with conexion.cursor() as cursor:
        cursor.execute(TABLAS_SIN_RLS)
        tablas = [fila[0] for fila in cursor.fetchall()]
        for tabla in tablas:
            cursor.execute(
                "ALTER TABLE public.{} ENABLE ROW LEVEL SECURITY".format(
                    conexion.ops.quote_name(tabla)
                )
            )
    return tablas


def activar_rls_tras_migrar(sender, using="default", **kwargs):
    """Receptor de ``post_migrate``: corre una sola vez por migrate."""
    if sender.label != "cuentas":
        return
    activar_rls(using=using)
