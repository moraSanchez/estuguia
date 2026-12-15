"""API del panel del equipo: editor de carreras (Bloques 13 y 14)."""
import pytest

from django.urls import reverse

from apps.catalogo.models import (
    Carrera,
    Instituto,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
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
        "sedes": [], "ofertas": [], "periodos": [],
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
    assert [(o["valor"], o["etiqueta"]) for o in datos["modalidades"]] == (
        OfertaSede.Modalidad.choices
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


# ---------------------------------------------------------------------
# Sedes e inscripción
# ---------------------------------------------------------------------
@pytest.fixture
def otra_sede(instituto, localidad):
    return Sede.objects.create(
        instituto=instituto, direccion="Belgrano 10", localidad=localidad
    )


@pytest.fixture
def oferta(carrera, sede):
    return OfertaSede.objects.create(
        carrera=carrera, sede=sede, modalidad="presencial", turnos="Noche"
    )


@pytest.fixture
def periodo(carrera, fuente):
    return PeriodoInscripcion.objects.create(
        carrera=carrera, ciclo_lectivo=2027, fecha_inicio="2026-11-01",
        fecha_fin="2027-03-01", fuente=fuente,
    )


def _oferta(sede, **datos):
    return {"sede": sede and sede.pk, "modalidad": "presencial",
            "turnos": "", **datos}


def _periodo(**datos):
    return {"ciclo_lectivo": "2028", "fecha_inicio": "2027-11-01",
            "fecha_fin": "2028-03-01", **datos}


def test_sedes_y_periodos_para_editar(
    equipo, cliente_admin, carrera, oferta, otra_sede, periodo, localidad
):
    ajeno = Instituto.objects.create(nombre="Otro", gestion="privada")
    Sede.objects.create(
        instituto=ajeno, direccion="Ajena 1", localidad=localidad
    )
    datos = equipo.get(_url(carrera)).json()
    assert datos["ofertas"] == [{
        "id": oferta.pk, "sede": oferta.sede_id, "modalidad": "presencial",
        "turnos": "Noche",
    }]
    assert datos["periodos"] == [{
        "id": periodo.pk, "ciclo_lectivo": 2027,
        "fecha_inicio": "2026-11-01", "fecha_fin": "2027-03-01",
    }]
    campo = cliente_admin.get(
        _web(carrera)
    ).context["ofertas"].forms[0].fields["sede"]
    assert len(datos["sedes"]) == 2
    assert [(s["id"], s["etiqueta"]) for s in datos["sedes"]] == [
        (valor.value, texto) for valor, texto in campo.choices if valor
    ]


def test_agregar_cambiar_y_quitar(
    equipo, administradora, carrera, oferta, otra_sede, periodo, fuente
):
    respuesta = guardar(
        equipo, carrera,
        # La nueva va primero: el orden de las filas no importa.
        ofertas=[
            _oferta(otra_sede, modalidad="a_distancia"),
            _oferta(oferta.sede, id=oferta.pk, turnos="Mañana"),
        ],
        periodos=[_periodo(), {"id": periodo.pk, "quitar": True}],
    )
    assert respuesta.status_code == 200, respuesta.json()
    datos = respuesta.json()["carrera"]
    assert [(o["sede"], o["modalidad"], o["turnos"])
            for o in datos["ofertas"]] == [
        (oferta.sede_id, "presencial", "Mañana"),
        (otra_sede.pk, "a_distancia", ""),
    ]
    assert [p["ciclo_lectivo"] for p in datos["periodos"]] == [2028]
    assert PeriodoInscripcion.objects.get().fuente == fuente
    auditadas = Auditoria.objects.filter(admin=administradora)
    assert auditadas.filter(
        entidad="catalogo.OfertaSede", entidad_id=oferta.pk
    ).values_list("campo", "valor_anterior", "valor_nuevo").get() == (
        "turnos", "Noche", "Mañana"
    )
    assert auditadas.filter(
        entidad="catalogo.PeriodoInscripcion", entidad_id=periodo.pk
    ).exists()


def test_las_filas_que_no_se_mandan_no_se_tocan(
    equipo, carrera, oferta, otra_sede, periodo
):
    for cambios in (
        {"requisitos": "DNI"}, {"ofertas": [], "periodos": []},
        {"ofertas": [_oferta(otra_sede)]},
    ):
        assert guardar(equipo, carrera, **cambios).status_code == 200
    assert carrera.ofertas.count() == 2
    assert list(carrera.periodos_inscripcion.all()) == [periodo]


def test_error_en_una_fila_no_guarda_nada(equipo, carrera, sede, oferta):
    respuesta = guardar(
        equipo, carrera, nombre="Otro", titulo="x" * 201,
        ofertas=[_oferta(None), {"id": oferta.pk, "quitar": True}],
        periodos=[_periodo(fecha_fin="2027-01-01")],
    )
    assert respuesta.status_code == 400
    datos = respuesta.json()
    assert list(datos) == ["titulo", "ofertas", "periodos"]
    assert [list(fila) for fila in datos["ofertas"]["filas"]] == [["sede"], []]
    assert datos["periodos"] == {
        "non_field_errors": [],
        "filas": [{
            "fecha_fin": ["Tiene que ser igual o posterior al inicio."],
        }],
    }
    carrera.refresh_from_db()
    assert carrera.nombre == "Analista de Sistemas"
    assert list(carrera.ofertas.all()) == [oferta]


REPETIDA = {"sede": ["Esa sede ya está cargada en otra fila."]}


def test_una_oferta_por_sede(equipo, carrera, oferta, otra_sede):
    def errores(*filas):
        respuesta = guardar(equipo, carrera, ofertas=list(filas))
        assert respuesta.status_code == 400
        assert respuesta.json()["ofertas"]["non_field_errors"] == []
        return respuesta.json()["ofertas"]["filas"]

    sede = oferta.sede
    assert errores(_oferta(otra_sede), _oferta(otra_sede)) == [{}, REPETIDA]
    # También con una fila que no se mandó.
    assert errores(_oferta(sede)) == [REPETIDA]
    otra = OfertaSede.objects.create(
        carrera=carrera, sede=otra_sede, modalidad="presencial"
    )
    # Intercambiarlas tampoco se puede.
    assert errores(
        _oferta(otra_sede, id=oferta.pk), _oferta(sede, id=otra.pk)
    ) == [REPETIDA, REPETIDA]
    # Quitar una fila y volver a cargar su sede, sí.
    assert guardar(equipo, carrera, ofertas=[
        _oferta(sede, modalidad="a_distancia"),
        {"id": oferta.pk, "quitar": True},
    ]).status_code == 200
    assert set(carrera.ofertas.values_list("sede", "modalidad")) == {
        (sede.pk, "a_distancia"), (otra_sede.pk, "presencial"),
    }


def _errores_web(formset):
    return {
        "non_field_errors": list(formset.non_form_errors()),
        "filas": [
            {"non_field_errors" if k == "__all__" else k: list(v)
             for k, v in errores.items()}
            for errores in formset.errors
        ],
    }


@pytest.mark.parametrize("clave, filas", [
    ("ofertas", [{"sede": "ajena"}]),
    ("ofertas", [{"modalidad": ""}]),
    ("ofertas", [{"modalidad": "virtual"}]),
    ("ofertas", [{"turnos": "x" * 101}]),
    ("ofertas", [{}, {}]),
    ("ofertas", [{"sede": "cargada"}]),
    ("periodos", [{"ciclo_lectivo": ""}]),
    ("periodos", [{"ciclo_lectivo": "abc"}]),
    ("periodos", [{"ciclo_lectivo": "-1"}]),
    ("periodos", [{"fecha_inicio": ""}]),
    ("periodos", [{"fecha_fin": "31/31/2027"}]),
    ("periodos", [{}, {"fecha_fin": "2020-01-01"}]),
])
def test_mismos_errores_de_filas_que_la_web(
    equipo, cliente_admin, carrera, oferta, otra_sede, localidad, clave, filas
):
    ajeno = Instituto.objects.create(nombre="Otro", gestion="privada")
    ajena = Sede.objects.create(
        instituto=ajeno, direccion="Ajena 1", localidad=localidad
    )
    if clave == "ofertas":
        sedes = {"ajena": ajena, "cargada": oferta.sede}
        filas = [
            {**_oferta(sedes.get(f.get("sede"), otra_sede)),
             **{k: v for k, v in f.items() if k != "sede"}}
            for f in filas
        ]
    else:
        filas = [_periodo(**f) for f in filas]
    post = {
        "nombre": carrera.nombre, "titulo": carrera.titulo,
        "area": carrera.area_id, "duracion_anios": "3", "requisitos": "",
        "fuente": carrera.fuente_id,
        "ofertas-TOTAL_FORMS": 0, "ofertas-INITIAL_FORMS": 0,
        "periodos-TOTAL_FORMS": 0, "periodos-INITIAL_FORMS": 0,
        f"{clave}-TOTAL_FORMS": len(filas),
    }
    for i, fila in enumerate(filas):
        post.update({f"{clave}-{i}-{k}": v for k, v in fila.items()})
    web = cliente_admin.post(_web(carrera), post)
    api = guardar(equipo, carrera, **{clave: filas})
    assert (web.status_code, api.status_code) == (400, 400)
    assert api.json() == {clave: _errores_web(web.context[clave])}


def test_fila_que_ya_no_existe(equipo, carrera, oferta, otra_sede):
    pk = oferta.pk
    oferta.delete()
    datos = guardar(
        equipo, carrera, ofertas=[_oferta(otra_sede, id=pk)]
    ).json()
    assert datos["ofertas"]["filas"] == [{
        "id": ["Ya no existe: alguien la quitó. Volvé a abrir la carrera."],
    }]
    # Quitar algo que ya no está no es un error.
    assert guardar(
        equipo, carrera, ofertas=[{"id": pk, "quitar": True}]
    ).status_code == 200


def test_no_toca_filas_de_otra_carrera(equipo, carrera, borrador, oferta):
    respuesta = guardar(
        equipo, borrador, ofertas=[{"id": oferta.pk, "quitar": True}]
    )
    assert respuesta.status_code == 200
    assert OfertaSede.objects.filter(pk=oferta.pk).exists()
