"""Editor de carreras del panel del equipo."""
import pytest

from django.urls import reverse

from apps.catalogo.models import (
    Carrera,
    Instituto,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
from apps.trazabilidad.models import Auditoria, FuenteDato

pytestmark = pytest.mark.django_db


def _url(carrera):
    return reverse("web:panel_carrera", args=[carrera.pk])


def _datos(carrera, accion="guardar", ofertas=(), periodos=(), **extra):
    datos = {
        "accion": accion,
        "nombre": carrera.nombre,
        "titulo": carrera.titulo,
        "area": carrera.area_id or "",
        "duracion_anios": carrera.duracion_anios or "",
        "requisitos": carrera.requisitos,
        "fuente": carrera.fuente_id,
        "ofertas-TOTAL_FORMS": len(ofertas),
        "ofertas-INITIAL_FORMS": 0,
        "periodos-TOTAL_FORMS": len(periodos),
        "periodos-INITIAL_FORMS": 0,
    }
    for i, oferta in enumerate(ofertas):
        datos.update({f"ofertas-{i}-{k}": v for k, v in oferta.items()})
    for i, periodo in enumerate(periodos):
        datos.update({f"periodos-{i}-{k}": v for k, v in periodo.items()})
    datos.update(extra)
    return datos


def test_solo_equipo(client, estudiante, carrera):
    assert client.get(_url(carrera)).status_code == 302
    client.force_login(estudiante)
    assert client.get(_url(carrera)).url == reverse("web:inicio")


def test_completar_y_publicar(cliente_admin, instituto, fuente, area, sede,
                              administradora):
    borrador = Carrera.objects.create(
        instituto=instituto, nombre="Enfermería", fuente=fuente
    )
    respuesta = cliente_admin.get(_url(borrador))
    assert respuesta.status_code == 200
    assert respuesta.context["faltan"]

    datos = _datos(
        borrador, accion="publicar", area=area.pk, titulo="Enfermero/a",
        duracion_anios="3",
        ofertas=[{"sede": sede.pk, "modalidad": "presencial",
                  "turnos": "Noche"}],
        periodos=[{"ciclo_lectivo": 2027, "fecha_inicio": "2026-11-01",
                   "fecha_fin": "2026-12-15"}],
    )
    respuesta = cliente_admin.post(_url(borrador), datos)
    assert respuesta.status_code == 302
    borrador.refresh_from_db()
    assert borrador.estado == Carrera.Estado.PUBLICADA
    assert borrador.verificado_en is not None
    assert OfertaSede.objects.get(carrera=borrador).turnos == "Noche"
    periodo = PeriodoInscripcion.objects.get(carrera=borrador)
    assert periodo.fuente == fuente  # hereda la fuente de la carrera
    # Auditoría igual que en el admin.
    assert Auditoria.objects.filter(
        entidad="catalogo.Carrera", entidad_id=borrador.pk, campo="titulo",
        admin=administradora,
    ).exists()
    assert Auditoria.objects.filter(entidad="catalogo.OfertaSede").exists()


def test_publicar_incompleta_muestra_errores(
    cliente_admin, instituto, fuente
):
    borrador = Carrera.objects.create(
        instituto=instituto, nombre="Sin datos", fuente=fuente
    )
    respuesta = cliente_admin.post(_url(borrador),
                                   _datos(borrador, accion="publicar"))
    assert respuesta.status_code == 400
    errores = respuesta.context["form"].errors
    assert {"area", "titulo", "duracion_anios"} <= set(errores)
    borrador.refresh_from_db()
    assert borrador.estado == Carrera.Estado.BORRADOR


def test_publicada_no_puede_quedar_incompleta(cliente_admin, publicada):
    respuesta = cliente_admin.post(_url(publicada),
                                   _datos(publicada, titulo=""))
    assert respuesta.status_code == 400
    publicada.refresh_from_db()
    assert publicada.titulo


def test_fuente_nueva(cliente_admin, carrera):
    cliente_admin.post(_url(carrera), _datos(
        carrera, nueva_fuente_tipo="sitio_web_oficial",
        nueva_fuente_url="https://instituto.example/carreras",
        nueva_fuente_fecha="2026-11-16",
    ))
    carrera.refresh_from_db()
    assert carrera.fuente.url_o_documento == (
        "https://instituto.example/carreras"
    )
    assert FuenteDato.objects.count() == 2


def test_sede_de_otro_instituto(cliente_admin, carrera, localidad):
    otro = Instituto.objects.create(nombre="Otro", gestion="estatal")
    ajena = Sede.objects.create(instituto=otro, direccion="Lejos 1",
                                localidad=localidad)
    respuesta = cliente_admin.post(_url(carrera), _datos(
        carrera, ofertas=[{"sede": ajena.pk, "modalidad": "presencial"}],
    ))
    assert respuesta.status_code == 400
    assert not OfertaSede.objects.exists()


def test_dar_de_baja(cliente_admin, carrera):
    cliente_admin.post(_url(carrera), {"accion": "baja"})
    carrera.refresh_from_db()
    assert carrera.estado == Carrera.Estado.DADA_DE_BAJA


def test_el_panel_enlaza_al_editor(cliente_admin, carrera):
    contenido = cliente_admin.get(reverse("web:panel")).content.decode()
    assert _url(carrera) in contenido
    assert "admin/catalogo/carrera" not in contenido
