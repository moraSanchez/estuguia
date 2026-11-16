"""RLS en las tablas de public (Supabase)."""
import pytest

from django.db import connection

from apps.catalogo.models import AreaEstudio
from apps.cuentas.seguridad_bd import activar_rls

pytestmark = pytest.mark.django_db


@pytest.mark.skipif(connection.vendor != "postgresql",
                    reason="RLS es de PostgreSQL")
def test_todas_las_tablas_de_public_tienen_rls():
    activar_rls()
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM pg_class "
            "WHERE relnamespace = 'public'::regnamespace "
            "AND relkind IN ('r', 'p') AND NOT relrowsecurity"
        )
        assert cursor.fetchone()[0] == 0
    # Django (dueño de las tablas) sigue leyendo y escribiendo.
    AreaEstudio.objects.create(nombre="Prueba RLS", codigo_riasec="I")
    assert AreaEstudio.objects.filter(nombre="Prueba RLS").exists()
