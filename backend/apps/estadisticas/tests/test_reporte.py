"""Reporte del panel institucional (RF25): agregados, umbral de
privacidad y comparación anonimizada con la zona."""
import io
from datetime import timedelta

import pytest

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.catalogo.models import Carrera, Instituto, OfertaSede, Sede
from apps.cuentas.models import Usuario
from apps.estadisticas import reporte
from apps.estadisticas.models import AccesoInstitucional, EventoUso
from apps.interacciones.models import Favorito

pytestmark = pytest.mark.django_db
Tipo = EventoUso.Tipo


@pytest.fixture(autouse=True)
def umbral_tres(settings):
    settings.ESTADISTICAS_UMBRAL_MINIMO = 3


def evento(carrera, tipo=Tipo.VISTA_CARRERA, usuario=None, visitante=None,
           hace_dias=0):
    visitante = visitante or f"x{EventoUso.objects.count()}"
    return EventoUso.objects.create(
        tipo=tipo, carrera=carrera, instituto_id=carrera.instituto_id,
        usuario=usuario, visitante=visitante,
        dia=timezone.localdate() - timedelta(days=hace_dias),
    )


def otra_carrera(nombre_instituto, area, fuente, localidad):
    instituto = Instituto.objects.create(
        nombre=nombre_instituto, gestion=Instituto.Gestion.PRIVADA
    )
    sede = Sede.objects.create(
        instituto=instituto, direccion="Sede", localidad=localidad
    )
    carrera = Carrera.objects.create(
        instituto=instituto, area=area, nombre="Analista", titulo="Analista",
        duracion_anios=3, fuente=fuente, estado=Carrera.Estado.PUBLICADA,
        verificado_en=timezone.now(),
    )
    OfertaSede.objects.create(
        carrera=carrera, sede=sede, modalidad=OfertaSede.Modalidad.PRESENCIAL
    )
    return carrera


class TotalesYSerieTests:
    def test_totales_y_conversion(self, publicada):
        for _ in range(4):
            evento(publicada)
        evento(publicada, Tipo.FAVORITO)
        evento(publicada, Tipo.SOLICITUD_INFORMACION)
        EventoUso.objects.create(
            tipo=Tipo.VISTA_INSTITUTO, instituto=publicada.instituto,
            visitante="i1",
        )
        # Fuera del período: no cuenta.
        evento(publicada, hace_dias=40)

        r = reporte.reporte_institucional(publicada.instituto, "30")

        assert r.totales["vistas_carreras"] == 4
        assert r.totales["vistas_ficha"] == 1
        assert r.totales["favoritos"] == 1
        assert r.totales["solicitudes"] == 1
        assert r.totales["conversion"] == 25.0
        assert len(r.serie) == 30
        assert r.serie[-1]["vistas"] == 5
        assert r.agrupado_por == "día"

    def test_periodo_largo_agrupa_por_semana(self, publicada):
        r = reporte.reporte_institucional(publicada.instituto, "90")
        assert r.agrupado_por == "semana"
        assert 13 <= len(r.serie) <= 14
        assert all(p["fecha"].weekday() == 0 for p in r.serie)

    def test_periodo_invalido_usa_30_dias(self, publicada):
        assert reporte.reporte_institucional(
            publicada.instituto, "999"
        ).dias == 30

    def test_sin_vistas_no_hay_conversion(self, publicada):
        r = reporte.reporte_institucional(publicada.instituto)
        assert r.totales["conversion"] is None


class PerfilTests:
    def test_oculto_bajo_el_umbral(self, publicada, crear_usuarios):
        for usuario in crear_usuarios(2):
            evento(publicada, usuario=usuario)
        r = reporte.reporte_institucional(publicada.instituto)
        assert r.perfil is None
        assert r.interesados == 2

    def test_grupos_chicos_van_a_otros(self, publicada, crear_usuarios,
                                       localidad):
        jovenes = crear_usuarios(3, rango_etario="18-20",
                                 localidad=localidad)
        otro = crear_usuarios(1, rango_etario="40+")
        for usuario in jovenes + otro:
            evento(publicada, usuario=usuario)

        r = reporte.reporte_institucional(publicada.instituto)

        assert r.interesados == 4
        # "40 años o más" tiene 1 persona: no se muestra sola.
        assert r.perfil["edad"] == [("18 a 20 años", 3), ("Otros", 1)]
        assert r.perfil["zona"] == [("CABA", 3), ("Otros", 1)]

    def test_eventos_anonimos_no_suman_al_perfil(self, publicada):
        for _ in range(5):
            evento(publicada)
        assert reporte.reporte_institucional(
            publicada.instituto
        ).perfil is None


class PersonasFavoritosTests:
    def test_cuenta_cada_persona_una_vez(self, publicada, crear_usuarios,
                                         localidad):
        segunda = Carrera.objects.create(
            instituto=publicada.instituto, area=publicada.area,
            nombre="Otra", titulo="Otra", duracion_anios=2,
            fuente=publicada.fuente, estado=Carrera.Estado.PUBLICADA,
            verificado_en=timezone.now(),
        )
        ana, beto, otra = crear_usuarios(3)
        Favorito.objects.create(usuario=ana, carrera=publicada)
        Favorito.objects.create(usuario=ana, carrera=segunda)
        Favorito.objects.create(usuario=beto, carrera=publicada)
        # Favorito de otro instituto: no suma.
        ajena = otra_carrera("Ajeno", publicada.area, publicada.fuente,
                             localidad)
        Favorito.objects.create(usuario=otra, carrera=ajena)

        r = reporte.reporte_institucional(publicada.instituto)
        assert r.personas_favoritos == 2
        salida = io.StringIO()
        reporte.escribir_csv(r, salida)
        assert (
            "Personas con carreras del instituto en favoritos (total);2"
            in salida.getvalue()
        )

    def test_sin_favoritos(self, publicada):
        r = reporte.reporte_institucional(publicada.instituto)
        assert r.personas_favoritos == 0


class ComparacionTests:
    def test_requiere_tres_institutos(self, publicada, area, fuente,
                                      localidad):
        evento(publicada)
        pares = [
            otra_carrera(f"Otro {i}", area, fuente, localidad)
            for i in range(2)
        ]
        r = reporte.reporte_institucional(publicada.instituto)
        assert r.carreras[0].promedio_zona is None
        assert r.carreras[0].instituciones_comparadas == 2

        pares.append(otra_carrera("Otro 3", area, fuente, localidad))
        for _ in range(6):
            evento(pares[0])
        evento(pares[1])
        r = reporte.reporte_institucional(publicada.instituto)
        # (6 + 1 + 0) / 3 carreras de otros institutos.
        assert r.carreras[0].promedio_zona == pytest.approx(2.3)
        assert r.carreras[0].vistas == 1


class CsvTests:
    def test_exporta_resumen_y_carreras(self, publicada):
        evento(publicada)
        r = reporte.reporte_institucional(publicada.instituto)
        salida = io.StringIO()
        reporte.escribir_csv(r, salida)
        texto = salida.getvalue()
        assert publicada.instituto.nombre in texto
        assert f"{publicada.nombre};1;0;0;" in texto
        assert "no de calidad académica" in texto
        assert "Perfil de interesados;No se muestra" in texto


class AccesoInstitucionalTests:
    def test_valida_rol_y_staff(self, publicada, django_user_model):
        lector = django_user_model.objects.create_user(
            email="lector@instituto.example", password="clave-segura-123",
            nombre="Lectora", rol=Usuario.Rol.LECTOR_INSTITUCIONAL,
        )
        acceso = AccesoInstitucional(
            usuario=lector, instituto=publicada.instituto
        )
        acceso.full_clean()

        lector.is_staff = True
        with pytest.raises(ValidationError):
            acceso.full_clean()

        estudiante = django_user_model.objects.create_user(
            email="e@example.com", password="clave-segura-123", nombre="E",
        )
        with pytest.raises(ValidationError):
            AccesoInstitucional(
                usuario=estudiante, instituto=publicada.instituto
            ).full_clean()
