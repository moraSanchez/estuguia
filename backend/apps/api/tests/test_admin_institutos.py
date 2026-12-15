"""API del panel del equipo: institutos y convenios (Bloque 18)."""
from datetime import date

import pytest

from django.contrib.auth.models import Permission
from django.urls import reverse
from django.utils import timezone

from apps.catalogo.models import Carrera, Convenio, Instituto, OfertaSede, Sede
from apps.suscripciones.models import PagoSuscripcion
from apps.trazabilidad.models import Auditoria, FuenteDato

pytestmark = pytest.mark.django_db

INSTITUTOS = reverse("api:administracion:institutos")
CONVENIOS = reverse("api:administracion:convenios")
ADMIN_INSTITUTOS = reverse("admin:catalogo_instituto_changelist")
ADMIN_CONVENIOS = reverse("admin:catalogo_convenio_changelist")


def url(nombre, pk):
    return reverse(f"api:administracion:{nombre}", args=[pk])


@pytest.fixture
def equipo(api, administradora):
    """La API con sesión del equipo."""
    api.force_authenticate(administradora)
    return api


@pytest.fixture
def convenio(instituto):
    return Convenio.objects.create(
        instituto=instituto, tipo=Convenio.Tipo.PILOTO,
        email_contacto="admisiones@instituto.example",
        fecha_inicio=date(2026, 1, 1),
    )


def ids(respuesta, clave):
    return [dato["id"] for dato in respuesta.json()[clave]]


def ids_admin(cliente, url_lista, parametros):
    respuesta = cliente.get(url_lista, parametros)
    return [obj.pk for obj in respuesta.context["cl"].result_list]


# ---------------------------------------------------------------------
# Acceso
# ---------------------------------------------------------------------
def _codigos(api, instituto, convenio):
    codigos = set()
    for lista, uno, pk in (
        (INSTITUTOS, "instituto", instituto.pk),
        (CONVENIOS, "convenio", convenio.pk),
    ):
        codigos |= {
            api.get(lista).status_code,
            api.post(lista, {}, format="json").status_code,
            api.get(
                reverse(f"api:administracion:opciones-{uno}")
            ).status_code,
            api.get(url(uno, pk)).status_code,
            api.patch(url(uno, pk), {}, format="json").status_code,
            api.get(url(f"borrado-{uno}", pk)).status_code,
            api.delete(url(uno, pk)).status_code,
        }
    return codigos


def test_solo_equipo(api, estudiante, instituto, convenio):
    assert _codigos(api, instituto, convenio) == {401}
    api.force_authenticate(estudiante)
    assert _codigos(api, instituto, convenio) == {403}


def test_los_permisos_del_admin(
    api, django_user_model, instituto, convenio, fuente, localidad
):
    """Cada acción pide su permiso de Django, no alcanza con el equipo."""
    staff = django_user_model.objects.create_user(
        email="staff@estuguia.example", password="clave-segura-123",
        nombre="Staff", declara_mayor_18=True, is_staff=True,
    )
    api.force_authenticate(staff)
    assert _codigos(api, instituto, convenio) == {403}

    def dar(permiso):
        staff.user_permissions.add(Permission.objects.get(codename=permiso))
        api.force_authenticate(django_user_model.objects.get(pk=staff.pk))

    dar("view_instituto")
    assert api.get(INSTITUTOS).json()["puede_crear"] is False
    datos = api.get(url("instituto", instituto.pk)).json()
    assert (datos["puede_editar"], datos["puede_borrar"]) == (False, False)
    cambios = {"telefono": "4444", "fuente": fuente.pk}
    uno = url("instituto", instituto.pk)
    assert api.patch(uno, cambios, format="json").status_code == 403
    assert api.get(CONVENIOS).status_code == 403

    dar("change_instituto")
    respuesta = api.patch(uno, cambios, format="json")
    assert respuesta.status_code == 200
    assert respuesta.json()["instituto"]["puede_editar"] is True
    assert api.delete(uno).status_code == 403
    cambios["sedes"] = [{
        "direccion": "Calle 1", "localidad": localidad.pk,
        "lat": "", "lng": "", "cueanexo": "",
    }]
    respuesta = api.patch(uno, cambios, format="json")
    assert respuesta.status_code == 403
    assert "sedes" in respuesta.json()["detail"]
    dar("add_sede")
    assert api.patch(uno, cambios, format="json").status_code == 200


# ---------------------------------------------------------------------
# Lista de institutos
# ---------------------------------------------------------------------
@pytest.mark.parametrize("filtros, del_admin", [
    ({}, {}),
    ({"gestion": "estatal"}, {"gestion__exact": "estatal"}),
    ({"convenio": "1"}, {"convenio_activo__exact": "1"}),
    ({"convenio": "0"}, {"convenio_activo__exact": "0"}),
    ({"q": "instituto prueba"}, {"q": "instituto prueba"}),
    ({"q": "0200001"}, {"q": "0200001"}),
    ({"q": "020000101"}, {"q": "020000101"}),
    ({"q": "nada"}, {"q": "nada"}),
])
def test_lista_de_institutos_como_el_admin(
    equipo, cliente_admin, instituto, localidad, filtros, del_admin
):
    otro = Instituto.objects.create(
        nombre="Escuela Técnica", gestion="estatal", cue="0200001",
        convenio_activo=True,
    )
    for anexo in ("020000101", "020000102"):
        Sede.objects.create(
            instituto=otro, direccion="Calle", localidad=localidad,
            cueanexo=anexo,
        )
    respuesta = equipo.get(INSTITUTOS, filtros)
    assert ids(respuesta, "institutos") == ids_admin(
        cliente_admin, ADMIN_INSTITUTOS, del_admin
    )
    assert respuesta.json()["total"] == len(ids(respuesta, "institutos"))


def test_datos_de_la_lista(equipo, instituto, sede):
    datos = equipo.get(INSTITUTOS, {"orden": "nada"}).json()
    assert (datos["orden"], datos["puede_crear"]) == ("nombre", True)
    assert datos["institutos"] == [{
        "id": instituto.pk, "nombre": "Instituto de Prueba", "cue": "",
        "gestion": "privada", "gestion_nombre": "Privada",
        "convenio_activo": False, "verificado_en": None, "cantidad_sedes": 1,
    }]


def test_orden_por_verificacion(equipo, instituto):
    otro = Instituto.objects.create(
        nombre="Otro", gestion="estatal", verificado_en=timezone.now()
    )

    def orden(clave):
        return ids(equipo.get(INSTITUTOS, {"orden": clave}), "institutos")

    assert orden("verificados") == [otro.pk, instituto.pk]
    assert orden("sin_verificar") == [instituto.pk, otro.pk]
    assert orden("-nombre") == [otro.pk, instituto.pk]


# ---------------------------------------------------------------------
# Editar institutos
# ---------------------------------------------------------------------
def _sede(localidad, **cambios):
    return {
        "direccion": "Av. Corrientes 1234", "localidad": localidad.pk,
        "lat": "", "lng": "", "cueanexo": "", **cambios,
    }


def test_alta_con_sede_auditada(equipo, administradora, localidad, fuente):
    respuesta = equipo.post(INSTITUTOS, {
        "nombre": "Nuevo", "gestion": "estatal", "cue": "0200000",
        "redes_sociales": {"instagram": "https://instagram.com/nuevo"},
        "fuente": fuente.pk,
        "sedes": [_sede(localidad, lat="-34.603722", cueanexo="020000000")],
    }, format="json")
    assert respuesta.status_code == 201, respuesta.json()
    datos = respuesta.json()
    assert datos["mensaje"] == "«Nuevo» agregado y auditado."
    instituto = Instituto.objects.get()
    assert datos["instituto"]["id"] == instituto.pk
    sede, = datos["instituto"]["sedes"]
    assert (sede["lat"], sede["lng"]) == ("-34.603722", None)
    assert sede["cantidad_carreras"] == 0
    registros = Auditoria.objects.all()
    assert {r.entidad for r in registros} == {
        "catalogo.Instituto", "catalogo.Sede"
    }
    assert all(
        r.fuente == fuente and r.admin == administradora for r in registros
    )


def test_guardar_solo_lo_que_cambia(equipo, instituto, sede, fuente):
    Instituto.objects.update(
        telefono="1111", verificado_en=timezone.now(),
        redes_sociales={"facebook": "https://facebook.com/x"},
        convenio_activo=True,
    )
    antes = Instituto.objects.get()
    respuesta = equipo.patch(
        url("instituto", instituto.pk),
        {"telefono": "2222", "fuente": fuente.pk}, format="json",
    )
    assert respuesta.status_code == 200
    ahora = Instituto.objects.get()
    assert ahora.telefono == "2222"
    assert ahora.redes_sociales == antes.redes_sociales
    assert ahora.verificado_en == antes.verificado_en
    assert ahora.convenio_activo is True
    registro = Auditoria.objects.get()
    assert (registro.campo, registro.valor_anterior) == ("telefono", "1111")


def test_fecha_de_verificacion_y_fuente_nueva(equipo, instituto):
    respuesta = equipo.patch(url("instituto", instituto.pk), {
        "verificado_en": "2026-12-01",
        "nueva_fuente_tipo": "sitio_web_oficial",
        "nueva_fuente_url": "https://nuevo.example",
        "nueva_fuente_fecha": "2026-12-01",
    }, format="json")
    assert respuesta.status_code == 200, respuesta.json()
    instituto.refresh_from_db()
    local = timezone.localtime(instituto.verificado_en)
    assert local.date() == date(2026, 12, 1)
    assert Auditoria.objects.get().fuente == FuenteDato.objects.get()
    # Vacía, la borra.
    equipo.patch(url("instituto", instituto.pk), {
        "verificado_en": "", "fuente": FuenteDato.objects.get().pk,
    }, format="json")
    instituto.refresh_from_db()
    assert instituto.verificado_en is None


def test_errores_por_campo(equipo, instituto, localidad):
    Instituto.objects.create(nombre="Otro", gestion="estatal", cue="123")
    respuesta = equipo.patch(url("instituto", instituto.pk), {
        "nombre": "", "cue": "123", "email_contacto": "x",
        "sedes": [
            _sede(localidad), _sede(localidad, direccion="", cueanexo="12"),
        ],
    }, format="json")
    assert respuesta.status_code == 400
    errores = respuesta.json()
    assert set(errores) == {
        "nombre", "cue", "email_contacto", "fuente", "sedes"
    }
    assert errores["cue"] == ["Ya hay otro instituto con ese CUE."]
    assert errores["fuente"] == ["Elegí una fuente o cargá una nueva."]
    primera, segunda = errores["sedes"]["filas"]
    assert primera == {}
    assert set(segunda) == {"direccion", "cueanexo"}
    assert not Auditoria.objects.exists()
    assert not Sede.objects.exists()


def test_cue_repetido_tambien_en_el_admin(cliente_admin, instituto, fuente):
    Instituto.objects.create(nombre="Otro", gestion="estatal", cue="123")
    respuesta = cliente_admin.post(
        reverse("admin:catalogo_instituto_change", args=[instituto.pk]),
        {
            "nombre": "X", "gestion": "privada", "cue": "123",
            "fuente_cambio": fuente.pk, "sedes-TOTAL_FORMS": "0",
            "sedes-INITIAL_FORMS": "0",
        },
    )
    errores = respuesta.context["adminform"].form.errors
    assert errores == {"cue": ["Ya hay otro instituto con ese CUE."]}


def test_cambiar_y_quitar_sedes(
    equipo, instituto, sede, carrera, localidad, fuente
):
    OfertaSede.objects.create(
        carrera=carrera, sede=sede, modalidad="presencial"
    )
    otra = Sede.objects.create(
        instituto=instituto, direccion="Z", localidad=localidad
    )
    uno = url("instituto", instituto.pk)
    cantidades = {
        s["id"]: s["cantidad_carreras"]
        for s in equipo.get(uno).json()["sedes"]
    }
    assert cantidades == {sede.pk: 1, otra.pk: 0}
    respuesta = equipo.patch(uno, {"fuente": fuente.pk, "sedes": [
        _sede(localidad, direccion="Nueva 1"),
        _sede(localidad, id=otra.pk, direccion="Cambiada 2"),
        _sede(localidad, id=sede.pk, quitar=True),
    ]}, format="json")
    assert respuesta.status_code == 200, respuesta.json()
    assert [s["direccion"] for s in respuesta.json()["instituto"]["sedes"]] \
        == ["Cambiada 2", "Nueva 1"]
    assert Auditoria.objects.filter(
        entidad="catalogo.Sede", entidad_id=sede.pk,
        campo="(registro eliminado)", fuente=fuente,
    ).exists()


@pytest.mark.parametrize("fila", [
    {"direccion": "Robada"}, {"quitar": True},
])
def test_no_toca_sedes_de_otro_instituto(
    equipo, instituto, sede, localidad, fuente, fila
):
    otro = Instituto.objects.create(nombre="Otro", gestion="estatal")
    equipo.patch(url("instituto", otro.pk), {
        "fuente": fuente.pk, "sedes": [_sede(localidad, id=sede.pk, **fila)],
    }, format="json")
    sede.refresh_from_db()
    assert (sede.direccion, sede.instituto) == (
        "Av. Siempre Viva 123", instituto
    )
    assert not otro.sedes.exists()


def test_sede_que_ya_no_existe(equipo, instituto, localidad, fuente):
    respuesta = equipo.patch(url("instituto", instituto.pk), {
        "fuente": fuente.pk, "sedes": [_sede(localidad, id=999)],
    }, format="json")
    assert respuesta.status_code == 400
    assert "Volvé a abrir el instituto" in respuesta.content.decode()


def test_opciones(equipo, localidad, fuente, instituto):
    datos = equipo.get(
        reverse("api:administracion:opciones-instituto")
    ).json()
    assert datos["localidades"] == [
        {"id": localidad.pk, "etiqueta": str(localidad)}
    ]
    assert datos["fuentes"] == [{"id": fuente.pk, "etiqueta": str(fuente)}]
    assert len(datos["tipos_fuente"]) == 4
    datos = equipo.get(
        reverse("api:administracion:opciones-convenio")
    ).json()
    assert datos["institutos"] == [
        {"id": instituto.pk, "etiqueta": instituto.nombre}
    ]
    assert [p["valor"] for p in datos["planes"]] == Convenio.Plan.values


# ---------------------------------------------------------------------
# Borrar
# ---------------------------------------------------------------------
def test_borrar_un_instituto(equipo, cliente_admin, instituto, carrera):
    previsto = equipo.get(url("borrado-instituto", instituto.pk)).json()
    assert previsto["se_puede"] and previsto["motivo"] == ""
    admin = cliente_admin.get(
        reverse("admin:catalogo_instituto_delete", args=[instituto.pk])
    )
    assert {d["nombre"]: d["cantidad"] for d in previsto["detalle"]} == {
        str(nombre): total for nombre, total in admin.context["model_count"]
    } == {"institutos": 1, "carreras": 1}
    respuesta = equipo.delete(url("instituto", instituto.pk))
    assert respuesta.json() == {
        "nivel": "exito", "texto": "Se borró «Instituto de Prueba».",
    }
    assert not Carrera.objects.exists()
    assert Auditoria.objects.get().campo == "(registro eliminado)"


def test_no_se_borra_lo_que_el_admin_no_deja(
    equipo, cliente_admin, instituto, sede
):
    """Con sedes, el admin no deja borrar el instituto: la app tampoco."""
    admin = cliente_admin.get(
        reverse("admin:catalogo_instituto_delete", args=[instituto.pk])
    )
    assert admin.context["perms_lacking"]
    previsto = equipo.get(url("borrado-instituto", instituto.pk)).json()
    assert not previsto["se_puede"]
    assert "(sede)" in previsto["motivo"]
    respuesta = equipo.delete(url("instituto", instituto.pk))
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"] == previsto["motivo"]
    assert Instituto.objects.exists()
    assert not Auditoria.objects.exists()


def test_no_se_borra_un_convenio_con_pagos(equipo, convenio):
    PagoSuscripcion.objects.create(
        convenio=convenio, plan="pro", monto=1000,
        estado=PagoSuscripcion.Estado.APPROVED,
    )
    datos = equipo.get(url("convenio", convenio.pk)).json()
    assert (datos["pagos"], datos["pagos_aprobados"]) == (1, 1)
    respuesta = equipo.delete(url("convenio", convenio.pk))
    assert respuesta.status_code == 409
    assert "registros asociados" in respuesta.json()["detail"]
    assert "<" not in respuesta.json()["detail"]
    assert Convenio.objects.exists()


def test_borrar_un_convenio(equipo, convenio):
    assert equipo.delete(url("convenio", convenio.pk)).status_code == 200
    assert not Convenio.objects.exists()
    respuesta = equipo.delete(url("convenio", convenio.pk))
    assert respuesta.status_code == 404
    assert respuesta.json()["detail"] == "Ese convenio ya no existe."


# ---------------------------------------------------------------------
# Convenios
# ---------------------------------------------------------------------
@pytest.mark.parametrize("filtros, del_admin", [
    ({}, {}),
    ({"tipo": "captacion"}, {"tipo__exact": "captacion"}),
    ({"estado": "vencido"}, {"estado__exact": "vencido"}),
    ({"plan": "pro"}, {"plan__exact": "pro"}),
    ({"suscripcion": "vencida"}, {"estado_suscripcion__exact": "vencida"}),
    ({"cancela": "1"}, {"cancelar_al_vencer__exact": "1"}),
    ({"q": "prueba"}, {"q": "prueba"}),
    ({"q": "otro@"}, {"q": "otro@"}),
])
def test_lista_de_convenios_como_el_admin(
    equipo, cliente_admin, convenio, filtros, del_admin
):
    Convenio.objects.create(
        instituto=Instituto.objects.create(nombre="B", gestion="estatal"),
        tipo="captacion", estado="vencido", plan="pro",
        estado_suscripcion="vencida", cancelar_al_vencer=True,
        email_contacto="otro@b.example", fecha_inicio=date(2026, 5, 1),
        suscripcion_vence=date(2026, 6, 1),
    )
    respuesta = equipo.get(CONVENIOS, filtros)
    esperados = ids_admin(cliente_admin, ADMIN_CONVENIOS, del_admin)
    assert esperados and ids(respuesta, "convenios") == esperados


def test_alta_de_convenio(equipo, administradora, instituto):
    respuesta = equipo.post(CONVENIOS, {
        "instituto": instituto.pk, "tipo": "piloto",
        "email_contacto": "a@b.example", "fecha_inicio": "2026-12-01",
    }, format="json")
    assert respuesta.status_code == 201, respuesta.json()
    datos = respuesta.json()["convenio"]
    assert datos["instituto_nombre"] == instituto.nombre
    # Los valores iniciales del admin.
    assert (datos["estado"], datos["plan"], datos["estado_suscripcion"]) == (
        "vigente", "basico", "activa"
    )
    assert datos["pagos"] == 0
    registros = Auditoria.objects.filter(entidad="catalogo.Convenio")
    assert registros.exists()
    assert all(r.admin == administradora for r in registros)


def test_cambiar_un_convenio(equipo, convenio):
    respuesta = equipo.patch(url("convenio", convenio.pk), {
        "plan": "pro", "suscripcion_vence": "2027-01-31",
        "cancelar_al_vencer": True,
    }, format="json")
    assert respuesta.status_code == 200
    convenio.refresh_from_db()
    assert convenio.suscripcion_vence == date(2027, 1, 31)
    assert convenio.email_contacto == "admisiones@instituto.example"
    assert set(Auditoria.objects.values_list("campo", flat=True)) == {
        "plan", "suscripcion_vence", "cancelar_al_vencer"
    }
    equipo.patch(
        url("convenio", convenio.pk), {"suscripcion_vence": ""},
        format="json",
    )
    convenio.refresh_from_db()
    assert convenio.suscripcion_vence is None


def test_errores_de_convenio_como_el_admin(equipo, cliente_admin):
    datos = {"email_contacto": "x", "tipo": "nada"}
    errores = equipo.post(CONVENIOS, datos, format="json").json()
    admin = cliente_admin.post(
        reverse("admin:catalogo_convenio_add"),
        {
            **datos, "estado": "vigente", "plan": "basico",
            "estado_suscripcion": "activa",
        },
    )
    assert errores == dict(admin.context["adminform"].form.errors)
    assert set(errores) == {
        "instituto", "tipo", "email_contacto", "fecha_inicio"
    }
