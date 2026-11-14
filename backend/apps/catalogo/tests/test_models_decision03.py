"""Pruebas de los cambios de modelo de la decisión 03."""
import pytest

from django.db import IntegrityError, transaction

from apps.catalogo.models import Carrera, Instituto, Sede

pytestmark = pytest.mark.django_db


class CarreraBorradorTests:
    def test_borrador_sin_area_titulo_ni_duracion(self, instituto, fuente):
        carrera = Carrera.objects.create(
            instituto=instituto, nombre="Profesorado de Inglés",
            fuente=fuente,
        )
        assert carrera.estado == Carrera.Estado.BORRADOR
        assert carrera.campos_faltantes_para_publicar() == [
            "área de estudio", "título", "duración (años)",
        ]

    def test_completa_no_tiene_faltantes(self, carrera):
        assert carrera.campos_faltantes_para_publicar() == []

    def test_la_base_impide_publicar_incompleta(self, instituto, fuente):
        with pytest.raises(IntegrityError), transaction.atomic():
            Carrera.objects.create(
                instituto=instituto, nombre="Profesorado de Inglés",
                fuente=fuente, estado=Carrera.Estado.PUBLICADA,
            )


class UnicidadPadronTests:
    def test_cue_unico_cuando_tiene_valor(self):
        Instituto.objects.create(nombre="A", cue="0200026",
                                 gestion=Instituto.Gestion.PRIVADA)
        with pytest.raises(IntegrityError), transaction.atomic():
            Instituto.objects.create(nombre="B", cue="0200026",
                                     gestion=Instituto.Gestion.PRIVADA)

    def test_cue_vacio_se_puede_repetir(self):
        for nombre in ("A", "B"):
            Instituto.objects.create(nombre=nombre,
                                     gestion=Instituto.Gestion.ESTATAL)
        assert Instituto.objects.filter(cue="").count() == 2

    def test_cueanexo_unico(self, instituto, localidad):
        Sede.objects.create(instituto=instituto, direccion="A 1",
                            localidad=localidad, cueanexo="020002600")
        with pytest.raises(IntegrityError), transaction.atomic():
            Sede.objects.create(instituto=instituto, direccion="B 2",
                                localidad=localidad, cueanexo="020002600")

    def test_sedes_sin_cueanexo(self, instituto, localidad):
        for direccion in ("A 1", "B 2"):
            Sede.objects.create(instituto=instituto, direccion=direccion,
                                localidad=localidad)
        assert Sede.objects.filter(cueanexo__isnull=True).count() == 2
