"""API del panel del equipo: editor de carreras (Bloque 13)."""
import pytest

from django.urls import reverse

from apps.catalogo.models import Carrera, OfertaSede
from apps.catalogo.services import publicar_carreras
from apps.trazabilidad.models import Auditoria, FuenteDato

pytestmark = pytest.mark.django_db

URL_OPCIONES = reverse("api:administracion:opciones-carrera")


def _url(carrera, nombre="carrera"):
    return reverse(f"api:administracion:{nombre}", args=[carrera.pk])


def _web(carrera):
    return reverse("web:panel_carrera", args=[carrera.pk])


@pytest.fixture
def equipo(api, administradora):
    api.force_authenticate(administradora)
    return api


@pytest.fixture
def borrador(instituto, fuente):
    return Carrera.objects.create(
        instituto=instituto, nombre="Enfermería", fuente=fuente
    )


@pytest.fixture
def publicada(carrera, administradora):
    publicar_carreras(
        Carrera.objects.filter(pk=carrera.pk), admin=administradora
    )
    Auditoria.objects.all().delete()
    carrera.refresh_from_db()
    return carrera


def guardar(api, carrera, **cambios):
    return api.patch(_url(carrera), cambios, format="json")


@pytest.mark.parametrize("con_sesion, codigo", [(False, 401), (True, 403)])
def test_solo_equipo(api, estudiante, carrera, con_sesion, codigo):
    if con_sesion:
        api.force_authenticate(estudiante)
    assert api.get(URL_OPCIONES).status_code == codigo
    assert api.get(_url(carrera)).status_code == codigo
    assert guardar(api, carrera, nombre="Otro").status_code == codigo
    assert api.post(_url(carrera, "baja-carrera")).status_code == codigo
    carrera.refresh_from_db()
    assert (carrera.nombre, carrera.estado) == (
        "Analista de Sistemas", "borrador"
    )


def test_datos_para_editar(equipo, borrador, fuente, instituto):
    assert equipo.get(_url(borrador)).json() == {
        "id": borrador.pk, "instituto": instituto.nombre,
        "nombre": "Enfermería", "titulo": "", "area": None,
        "duracion_anios": None, "requisitos": "",
        "fuente": {
            "id": fuente.pk, "etiqueta": str(fuente),
            "url_o_documento": fuente.url_o_documento,
        },
        "estado": "borrador", "estado_nombre": "Borrador (sin publicar)",
        "verificado_en": None,
        "faltan": borrador.campos_faltantes_para_publicar(),
    }


def test_mismas_opciones_que_la_web(equipo, cliente_admin, carrera):
    FuenteDato.objects.create(
        tipo="datos_abiertos", url_o_documento="Padrón",
        fecha_obtencion="2020-01-01",
    )
    datos = equipo.get(URL_OPCIONES).json()
    campos = cliente_admin.get(_web(carrera)).context["form"].fields
    for clave, campo in [("areas", "area"), ("fuentes", "fuente")]:
        assert [(o["id"], o["etiqueta"]) for o in datos[clave]] == [
            (valor.value, texto)
            for valor, texto in campos[campo].choices if valor
        ]
    assert [(o["valor"], o["etiqueta"]) for o in datos["tipos_fuente"]] == (
        FuenteDato.Tipo.choices
    )


def test_inexistente(equipo, carrera):
    carrera.pk = 99999
    for respuesta in (
        equipo.get(_url(carrera)), guardar(equipo, carrera, nombre="X"),
        equipo.post(_url(carrera, "baja-carrera")),
    ):
        assert respuesta.status_code == 404
        assert respuesta.json()["detail"] == "Esa carrera ya no existe."


# ---------------------------------------------------------------------
# Guardar y publicar
# ---------------------------------------------------------------------
def test_guardar_audita_y_no_publica(equipo, administradora, borrador, area):
    respuesta = guardar(
        equipo, borrador, nombre=" Enfermería Universal ", area=area.pk,
        titulo="Enfermero/a",
    )
    assert respuesta.status_code == 200
    datos = respuesta.json()
    assert datos["mensaje"] == "Cambios guardados y auditados."
    assert datos["carrera"]["nombre"] == "Enfermería Universal"
    assert len(datos["carrera"]["faltan"]) == 1
    borrador.refresh_from_db()
    assert (borrador.estado, borrador.verificado_en) == ("borrador", None)
    assert set(Auditoria.objects.filter(
        entidad="catalogo.Carrera", entidad_id=borrador.pk,
        admin=administradora,
    ).values_list("campo", flat=True)) == {"nombre", "area", "titulo"}


def test_lo_que_no_se_manda_no_cambia(equipo, carrera, sede):
    OfertaSede.objects.create(
        carrera=carrera, sede=sede, modalidad="presencial"
    )
    assert guardar(equipo, carrera, requisitos="DNI").status_code == 200
    carrera.refresh_from_db()
    assert carrera.requisitos == "DNI"
    assert carrera.titulo == "Analista de Sistemas"
    assert carrera.area is not None and carrera.duracion_anios == 3
    assert carrera.ofertas.count() == 1


def test_completar_y_publicar(equipo, borrador, area):
    respuesta = guardar(
        equipo, borrador, area=area.pk, titulo="Enfermero/a",
        duracion_anios="2.5", publicar=True,
    )
    assert respuesta.json()["mensaje"] == (
        "«Enfermería» guardada, publicada y verificada hoy. "
        "Ya se ve en el buscador."
    )
    carrera = respuesta.json()["carrera"]
    assert carrera["estado"] == "publicada"
    assert carrera["duracion_anios"] == "2.5"
    assert carrera["verificado_en"]
    otra_vez = guardar(equipo, borrador, publicar=True).json()
    assert otra_vez["mensaje"] == "«Enfermería» guardada y verificada hoy."


def test_si_falla_no_cambia_nada(equipo, borrador):
    respuesta = guardar(
        equipo, borrador, nombre="Otro", publicar=True,
        nueva_fuente_tipo="datos_abiertos", nueva_fuente_url="Padrón",
        nueva_fuente_fecha="2026-11-16",
    )
    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "area": ["Elegí el área para publicarla."],
        "titulo": ["Indicá el título para publicarla."],
        "duracion_anios": ["Indicá la duración para publicarla."],
    }
    borrador.refresh_from_db()
    assert borrador.nombre == "Enfermería"
    assert FuenteDato.objects.count() == 1
    assert not Auditoria.objects.exists()


def test_fuente_nueva_reemplaza(equipo, carrera):
    datos = guardar(
        equipo, carrera, nueva_fuente_tipo="sitio_web_oficial",
        nueva_fuente_url="https://instituto.example/carreras",
        nueva_fuente_fecha="2026-11-16",
    ).json()
    assert datos["carrera"]["fuente"]["etiqueta"] == (
        "Sitio web oficial: https://instituto.example/carreras"
    )
    assert FuenteDato.objects.count() == 2


@pytest.mark.parametrize("cambios", [
    {"nombre": ""}, {"nombre": "x" * 201}, {"titulo": "x" * 201},
    {"area": 99999}, {"duracion_anios": "abc"}, {"duracion_anios": "2.55"},
    {"duracion_anios": "-1"}, {"duracion_anios": "100"}, {"fuente": None},
    {"fuente": 99999}, {"nueva_fuente_tipo": "datos_abiertos"},
    {"nueva_fuente_url": "https://x.example"},
    {"nueva_fuente_tipo": "otro", "nueva_fuente_url": "x",
     "nueva_fuente_fecha": "2026-11-16"},
    {"nueva_fuente_tipo": "datos_abiertos", "nueva_fuente_url": "x",
     "nueva_fuente_fecha": "31/31/2026"},
])
def test_mismos_errores_que_la_web(equipo, cliente_admin, carrera, cambios):
    web = cliente_admin.post(_web(carrera), {
        "nombre": carrera.nombre, "titulo": carrera.titulo,
        "area": carrera.area_id, "duracion_anios": "3", "requisitos": "",
        "fuente": carrera.fuente_id,
        "ofertas-TOTAL_FORMS": 0, "ofertas-INITIAL_FORMS": 0,
        "periodos-TOTAL_FORMS": 0, "periodos-INITIAL_FORMS": 0,
        **{k: "" if v is None else v for k, v in cambios.items()},
    })
    api = guardar(equipo, carrera, **cambios)
    assert (web.status_code, api.status_code) == (400, 400)
    assert api.json() == {
        campo: list(errores)
        for campo, errores in web.context["form"].errors.items()
    }


@pytest.mark.parametrize("cambios, campo", [
    ({"area": "x"}, "area"), ({"nombre": ["x"]}, "nombre"),
    ({"publicar": "quizás"}, "publicar"), ({"nombre": None}, "nombre"),
])
def test_tipos_invalidos(equipo, carrera, cambios, campo):
    respuesta = guardar(equipo, carrera, **cambios)
    assert respuesta.status_code == 400
    assert list(respuesta.json()) == [campo]


def test_publicada_no_puede_quedar_incompleta(equipo, publicada):
    respuesta = guardar(equipo, publicada, titulo="")
    assert list(respuesta.json()) == ["titulo"]


# ---------------------------------------------------------------------
# Baja
# ---------------------------------------------------------------------
def test_dar_de_baja_y_volver_a_publicar(equipo, administradora, publicada):
    datos = equipo.post(_url(publicada, "baja-carrera")).json()
    assert datos["mensaje"] == (
        f"«{publicada.nombre}» quedó dada de baja: ya no se muestra."
    )
    assert datos["carrera"]["estado"] == "dada_de_baja"
    assert Auditoria.objects.filter(
        campo="estado", admin=administradora
    ).count() == 1
    # Como en la web, desde el editor se puede volver a publicar.
    assert guardar(equipo, publicada, publicar=True).status_code == 200
    publicada.refresh_from_db()
    assert publicada.estado == "publicada"
