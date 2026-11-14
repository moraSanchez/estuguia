"""Pruebas del panel de administración del catálogo (RF14, RF15)."""
import pytest

from django.urls import reverse

from apps.catalogo.models import Carrera, Instituto, Sede
from apps.trazabilidad.models import Auditoria

pytestmark = pytest.mark.django_db


def _gestion(prefijo, total=1, iniciales=0):
    return {
        f"{prefijo}-TOTAL_FORMS": str(total),
        f"{prefijo}-INITIAL_FORMS": str(iniciales),
        f"{prefijo}-MIN_NUM_FORMS": "0",
        f"{prefijo}-MAX_NUM_FORMS": "1000",
    }


def _datos_instituto(localidad, fuente=None):
    datos = {
        "nombre": "Instituto Nuevo",
        "cue": "0200000",
        "gestion": Instituto.Gestion.ESTATAL,
        "sitio_web": "",
        "email_contacto": "",
        "telefono": "",
        "redes_sociales": "",
        "verificado_en_0": "",
        "verificado_en_1": "",
        **_gestion("sedes"),
        "sedes-0-direccion": "Av. Corrientes 1234",
        "sedes-0-localidad": str(localidad.pk),
        "sedes-0-lat": "",
        "sedes-0-lng": "",
    }
    if fuente is not None:
        datos["fuente_cambio"] = str(fuente.pk)
    return datos


def _datos_carrera(instituto, area, fuente, sede):
    return {
        "instituto": str(instituto.pk),
        "area": str(area.pk),
        "nombre": "Tecnicatura en Programación",
        "titulo": "Técnico Superior en Programación",
        "duracion_anios": "2.5",
        "requisitos": "Secundario completo",
        "fuente": str(fuente.pk),
        **_gestion("ofertas"),
        "ofertas-0-sede": str(sede.pk),
        "ofertas-0-modalidad": "presencial",
        "ofertas-0-turnos": "noche",
        **_gestion("periodos_inscripcion"),
        "periodos_inscripcion-0-ciclo_lectivo": "2027",
        "periodos_inscripcion-0-fecha_inicio": "2026-11-01",
        "periodos_inscripcion-0-fecha_fin": "2027-02-28",
        "periodos_inscripcion-0-fuente": str(fuente.pk),
    }


class IdentidadVisualTests:
    @pytest.mark.parametrize("nombre", [
        "admin:index",
        "admin:catalogo_instituto_changelist",
        "admin:catalogo_instituto_add",
        "admin:catalogo_carrera_changelist",
        "admin:catalogo_carrera_add",
        "admin:monitoreo_alertacambio_changelist",
        "admin:trazabilidad_auditoria_changelist",
    ])
    def test_paginas_con_estilo_estuguia(self, cliente_admin, nombre):
        respuesta = cliente_admin.get(reverse(nombre))
        assert respuesta.status_code == 200
        html = respuesta.content.decode()
        assert "admin/css/estuguia_admin.css" in html
        assert 'class="eg-logo"' in html
        assert "Plus+Jakarta+Sans" in html
        # Sin modo oscuro: el sitio de ESTUGUIA es solo claro.
        assert "admin/css/dark_mode.css" not in html

    def test_login_con_estilo_estuguia(self, client):
        respuesta = client.get(reverse("admin:login"))
        assert respuesta.status_code == 200
        assert 'class="eg-logo"' in respuesta.content.decode()


class InstitutoAdminTests:
    def test_fuente_obligatoria(self, cliente_admin, localidad):
        respuesta = cliente_admin.post(
            reverse("admin:catalogo_instituto_add"),
            _datos_instituto(localidad),
        )
        assert respuesta.status_code == 200
        assert "fuente_cambio" in respuesta.context["adminform"].form.errors
        assert not Instituto.objects.exists()

    def test_alta_con_sede_queda_auditada(
        self, cliente_admin, administradora, localidad, fuente
    ):
        respuesta = cliente_admin.post(
            reverse("admin:catalogo_instituto_add"),
            _datos_instituto(localidad, fuente),
        )
        assert respuesta.status_code == 302

        instituto = Instituto.objects.get()
        sede = Sede.objects.get()
        assert instituto.redes_sociales == {}
        assert sede.instituto == instituto

        del_instituto = Auditoria.objects.filter(
            entidad="catalogo.Instituto", entidad_id=instituto.pk
        )
        de_la_sede = Auditoria.objects.filter(
            entidad="catalogo.Sede", entidad_id=sede.pk
        )
        assert del_instituto.filter(campo="nombre").exists()
        assert de_la_sede.filter(campo="direccion").exists()
        for registro in [*del_instituto, *de_la_sede]:
            assert registro.fuente == fuente
            assert registro.admin == administradora

    def test_modificacion_audita_valor_anterior(
        self, cliente_admin, instituto, localidad, fuente
    ):
        datos = _datos_instituto(localidad, fuente)
        datos["nombre"] = "Instituto Renombrado"
        datos["gestion"] = instituto.gestion
        datos["cue"] = ""
        datos.update(_gestion("sedes", total=0))

        respuesta = cliente_admin.post(
            reverse(
                "admin:catalogo_instituto_change", args=[instituto.pk]
            ),
            datos,
        )

        assert respuesta.status_code == 302
        registro = Auditoria.objects.get(
            entidad="catalogo.Instituto", campo="nombre"
        )
        assert registro.valor_anterior == "Instituto de Prueba"
        assert registro.valor_nuevo == "Instituto Renombrado"


class CarreraAdminTests:
    def test_alta_con_inlines_queda_en_borrador_y_auditada(
        self, cliente_admin, instituto, area, fuente, sede
    ):
        respuesta = cliente_admin.post(
            reverse("admin:catalogo_carrera_add"),
            _datos_carrera(instituto, area, fuente, sede),
        )
        assert respuesta.status_code == 302

        carrera = Carrera.objects.get()
        assert carrera.estado == Carrera.Estado.BORRADOR
        assert carrera.verificado_en is None
        assert carrera.ofertas.get().sede == sede
        periodo = carrera.periodos_inscripcion.get()

        entidades = set(
            Auditoria.objects.values_list("entidad", flat=True)
        )
        assert entidades == {
            "catalogo.Carrera",
            "catalogo.OfertaSede",
            "catalogo.PeriodoInscripcion",
        }
        assert Auditoria.objects.filter(
            entidad="catalogo.PeriodoInscripcion", entidad_id=periodo.pk,
            fuente=fuente,
        ).exists()

    def test_estado_no_se_edita_en_el_formulario(
        self, cliente_admin, instituto, area, fuente, sede
    ):
        datos = _datos_carrera(instituto, area, fuente, sede)
        datos["estado"] = Carrera.Estado.PUBLICADA
        cliente_admin.post(reverse("admin:catalogo_carrera_add"), datos)
        assert Carrera.objects.get().estado == Carrera.Estado.BORRADOR

    def test_rechaza_sede_de_otro_instituto(
        self, cliente_admin, instituto, area, fuente, localidad
    ):
        otro = Instituto.objects.create(
            nombre="Otro Instituto", gestion=Instituto.Gestion.ESTATAL
        )
        sede_ajena = Sede.objects.create(
            instituto=otro, direccion="Calle Falsa 123", localidad=localidad
        )

        respuesta = cliente_admin.post(
            reverse("admin:catalogo_carrera_add"),
            _datos_carrera(instituto, area, fuente, sede_ajena),
        )

        assert respuesta.status_code == 200
        assert "no pertenece al instituto" in respuesta.content.decode()
        assert not Carrera.objects.exists()

    def test_accion_publicar(self, cliente_admin, carrera):
        respuesta = cliente_admin.post(
            reverse("admin:catalogo_carrera_changelist"),
            {"action": "accion_publicar", "_selected_action": [carrera.pk]},
        )

        assert respuesta.status_code == 302
        carrera.refresh_from_db()
        assert carrera.estado == Carrera.Estado.PUBLICADA
        assert carrera.verificado_en is not None

    def test_accion_dar_de_baja(self, cliente_admin, carrera):
        cliente_admin.post(
            reverse("admin:catalogo_carrera_changelist"),
            {
                "action": "accion_dar_de_baja",
                "_selected_action": [carrera.pk],
            },
        )
        carrera.refresh_from_db()
        assert carrera.estado == Carrera.Estado.DADA_DE_BAJA

    def test_borrar_queda_auditado(self, cliente_admin, carrera):
        pk = carrera.pk
        respuesta = cliente_admin.post(
            reverse("admin:catalogo_carrera_delete", args=[pk]),
            {"post": "yes"},
        )
        assert respuesta.status_code == 302
        assert Auditoria.objects.filter(
            entidad="catalogo.Carrera", entidad_id=pk,
            campo="(registro eliminado)",
        ).exists()


class AuditoriaAdminTests:
    def test_es_de_solo_lectura(self, cliente_admin):
        respuesta = cliente_admin.get(
            reverse("admin:trazabilidad_auditoria_add")
        )
        assert respuesta.status_code == 403
