"""Pruebas de las pestañas Comunidad y Panel admin del sitio."""
from urllib.parse import quote

import pytest

from django.urls import reverse

from apps.catalogo.models import Carrera, Instituto
from apps.comunidad.models import Publicacion, Respuesta
from apps.cuentas import avatar
from apps.trazabilidad.models import Auditoria

pytestmark = pytest.mark.django_db

TEXTO = "Quiero saber si se puede cursar trabajando de día."


def _datos_consulta(**extra):
    return {"tipo": "consulta", "categoria": "cursada",
            "titulo": "¿Turno noche?", "texto": TEXTO,
            "relacion": "aspirante", **extra}


class ComunidadTests:
    def test_publicar_requiere_sesion(self, client):
        respuesta = client.post(reverse("web:comunidad_publicar"),
                                _datos_consulta())
        assert respuesta.status_code == 302
        assert reverse("web:ingresar") in respuesta.url
        assert not Publicacion.objects.exists()

    def test_publicar_consulta(self, client, estudiante):
        client.force_login(estudiante)
        respuesta = client.post(reverse("web:comunidad_publicar"),
                                _datos_consulta())
        assert respuesta.status_code == 302
        publicacion = Publicacion.objects.get()
        assert publicacion.estado == Publicacion.Estado.PUBLICADA

        # Se ve al instante, también sin sesión.
        contenido = client.get(reverse("web:comunidad")).content.decode()
        assert "data-mensaje" not in contenido  # sin carteles flotantes
        assert "moderación" not in contenido
        assert "públicas al instante" in contenido
        client.logout()
        assert "¿Turno noche?" in client.get(
            reverse("web:comunidad")
        ).content.decode()

    def test_el_detalle_no_tiene_minimo(self, client, estudiante):
        client.force_login(estudiante)
        publicar = reverse("web:comunidad_publicar")
        assert client.post(
            publicar, _datos_consulta(texto=" ")).status_code == 400
        assert client.post(
            publicar, _datos_consulta(texto="¿Sí?")).status_code == 302
        assert "20 caracteres" not in (
            client.get(reverse("web:comunidad")).content.decode()
        )

    def test_un_solo_boton_para_publicar(self, client, estudiante):
        def partes(**filtros):
            html = client.get(reverse("web:comunidad"), filtros)
            banner, listado = html.content.decode().split(
                'aria-label="Publicaciones"')
            boton = 'data-abrir="dialogo-publicar"'
            return banner.count(boton), listado.count(boton)

        assert partes() == (0, 0)  # sin sesión: «Ingresá para participar»
        client.force_login(estudiante)
        assert partes() == (0, 1)  # vacío: en la tarjeta
        assert partes(categoria="guardadas") == (1, 0)
        client.post(reverse("web:comunidad_publicar"), _datos_consulta())
        assert partes() == (1, 0)  # con publicaciones: en el banner
        assert partes(q="zzzz") == (0, 1)

    def test_formulario_sin_casilla_de_normas(self, client, estudiante):
        client.force_login(estudiante)
        html = client.get(reverse("web:comunidad")).content.decode()
        assert 'name="normas"' not in html
        assert "Enviar a moderación" not in html

    def test_formulario_invalido_reabre_el_dialogo(self, client, estudiante):
        client.force_login(estudiante)
        respuesta = client.post(reverse("web:comunidad_publicar"),
                                _datos_consulta(texto=""))
        assert respuesta.status_code == 400
        assert respuesta.context["abrir_formulario"]
        assert "data-abrir-al-cargar" in respuesta.content.decode()

    def test_resena_desde_el_sitio(self, client, estudiante, instituto):
        client.force_login(estudiante)
        client.post(reverse("web:comunidad_publicar"), _datos_consulta(
            tipo="resena", categoria="", instituto=instituto.pk, puntaje="4",
        ))
        resena = Publicacion.objects.get()
        assert (resena.tipo, resena.puntaje, resena.instituto) == (
            "resena", 4, instituto,
        )

    def test_votar_y_denunciar(self, client, estudiante, administradora):
        publicacion = Publicacion.objects.create(
            autor=administradora, tipo="consulta", categoria="cursada",
            relacion="egresado", titulo="Pregunta", texto=TEXTO,
            estado=Publicacion.Estado.PUBLICADA,
        )
        client.force_login(estudiante)
        client.post(reverse("web:comunidad_votar", args=[publicacion.pk]))
        assert publicacion.votos.count() == 1
        client.post(reverse("web:comunidad_denunciar",
                            args=[publicacion.pk]), {
            "motivo": "Publicidad / Spam"})
        assert publicacion.denuncias.count() == 1

    def test_no_se_vota_lo_no_publicado(self, client, estudiante):
        publicacion = Publicacion.objects.create(
            autor=estudiante, tipo="consulta", categoria="cursada",
            relacion="aspirante", titulo="Pendiente", texto=TEXTO,
        )
        client.force_login(estudiante)
        respuesta = client.post(
            reverse("web:comunidad_votar", args=[publicacion.pk])
        )
        assert respuesta.status_code == 404

    def test_redireccion_segura(self, client, estudiante, administradora):
        publicacion = Publicacion.objects.create(
            autor=administradora, tipo="consulta", categoria="cursada",
            relacion="egresado", titulo="Pregunta", texto=TEXTO,
            estado=Publicacion.Estado.PUBLICADA,
        )
        client.force_login(estudiante)
        respuesta = client.post(
            reverse("web:comunidad_votar", args=[publicacion.pk]),
            {"next": "https://sitio-malicioso.example/"},
        )
        assert respuesta.url.startswith(reverse("web:comunidad"))


class GestionarPropiaTests:
    @pytest.fixture
    def publicacion(self, estudiante):
        return Publicacion.objects.create(
            autor=estudiante, tipo="consulta", categoria="cursada",
            relacion="aspirante", titulo="Pregunta", texto=TEXTO,
            estado=Publicacion.Estado.PUBLICADA,
        )

    @pytest.fixture
    def rutas(self, publicacion):
        return [reverse(f"web:comunidad_{accion}", args=[publicacion.pk])
                for accion in ("editar", "eliminar")]

    def test_controles_solo_para_el_autor(self, client, rutas, estudiante,
                                          administradora):
        def html():
            return client.get(reverse("web:comunidad")).content.decode()

        assert not any(ruta in html() for ruta in rutas)
        client.force_login(administradora)
        assert not any(ruta in html() for ruta in rutas)
        client.force_login(estudiante)
        assert all(ruta in html() for ruta in rutas)

    def test_editar_y_guardar(self, client, publicacion, rutas, estudiante):
        client.force_login(estudiante)
        formulario = client.get(rutas[0])
        assert formulario.context["form"]["titulo"].value() == "Pregunta"
        respuesta = client.post(rutas[0], {
            "titulo": "Otra", "texto": TEXTO, "categoria": "inscripcion",
            "next": "/comunidad/?page=2",
        })
        assert respuesta.url == (
            f"/comunidad/?page=2#publicacion-{publicacion.pk}"
        )
        publicacion.refresh_from_db()
        assert (publicacion.titulo, publicacion.categoria,
                publicacion.estado) == ("Otra", "inscripcion", "publicada")

    def test_errores_en_el_formulario(self, client, publicacion, rutas,
                                      estudiante):
        client.force_login(estudiante)
        respuesta = client.post(rutas[0], {
            "titulo": "Otra", "texto": TEXTO, "categoria": "",
        })
        assert respuesta.status_code == 400
        assert "categoria" in respuesta.context["form"].errors
        publicacion.refresh_from_db()
        assert publicacion.titulo == "Pregunta"

    def test_eliminar(self, client, rutas, estudiante):
        client.force_login(estudiante)
        assert client.get(rutas[1]).status_code == 405
        assert client.post(rutas[1]).url == reverse("web:comunidad")
        assert not Publicacion.objects.exists()

    def test_nadie_mas_puede(self, client, publicacion, rutas,
                             administradora):
        datos = {"titulo": "Ajena", "texto": TEXTO, "categoria": "cursada"}
        for ruta in rutas:
            assert reverse("web:ingresar") in client.post(ruta, datos).url
        client.force_login(administradora)
        assert client.get(rutas[0]).status_code == 404
        for ruta in rutas:
            assert client.post(ruta, datos).status_code == 404
        publicacion.refresh_from_db()
        assert publicacion.titulo == "Pregunta"


class GuardadasTests:
    @pytest.fixture
    def publicacion(self, administradora):
        return Publicacion.objects.create(
            autor=administradora, tipo="consulta", categoria="cursada",
            relacion="egresado", titulo="Turno vespertino", texto=TEXTO,
            estado=Publicacion.Estado.PUBLICADA,
        )

    @pytest.fixture
    def ruta(self, publicacion):
        return reverse("web:comunidad_guardar", args=[publicacion.pk])

    def test_guardar_ver_y_quitar(self, client, publicacion, ruta,
                                  estudiante):
        client.force_login(estudiante)
        filtro = reverse("web:comunidad") + "?categoria=guardadas"
        assert "Todavía no guardaste" in client.get(filtro).content.decode()

        assert client.get(ruta).status_code == 405
        respuesta = client.post(ruta, {"next": "/comunidad/?page=1"})
        assert respuesta.url == (
            f"/comunidad/?page=1#publicacion-{publicacion.pk}"
        )
        html = client.get(filtro).content.decode()
        assert "Turno vespertino" in html and "Quitar de guardadas" in html

        client.post(ruta)
        assert "Turno vespertino" not in client.get(filtro).content.decode()

    def test_menu_segun_quien_mira(self, client, publicacion, ruta,
                                   estudiante, administradora):
        def html():
            return client.get(reverse("web:comunidad")).content.decode()

        editar = reverse("web:comunidad_editar", args=[publicacion.pk])
        assert ruta not in html() and "Guardadas" not in html()
        client.force_login(estudiante)
        assert ruta in html() and editar not in html()
        client.force_login(administradora)  # la autora
        assert ruta in html() and editar in html()

    def test_eliminar_usa_el_dialogo_del_sitio(self, client, publicacion,
                                               administradora):
        Publicacion.objects.update(titulo='"><b>x</b>')
        client.force_login(administradora)
        html = client.get(reverse("web:comunidad")).content.decode()
        assert 'id="dialogo-confirmar"' in html
        assert 'data-confirmar-titulo="¿Eliminar publicación?"' in html
        assert "<b>x</b>" not in html  # el título va escapado

    def test_pide_sesion(self, client, ruta):
        assert reverse("web:ingresar") in client.post(ruta).url
        filtro = client.get(reverse("web:comunidad"),
                            {"categoria": "guardadas"})
        assert filtro.url.startswith(reverse("web:ingresar"))

    def test_no_se_guarda_lo_que_no_se_ve(self, client, ruta, estudiante):
        Publicacion.objects.update(estado=Publicacion.Estado.PENDIENTE)
        client.force_login(estudiante)
        assert client.post(ruta).status_code == 404


class VinculosYTemasTests:
    """Instituto o carrera en las consultas, etiquetas y temas."""

    URL = reverse("web:comunidad")

    def _publicar(self, client, **extra):
        respuesta = client.post(
            reverse("web:comunidad_publicar"), _datos_consulta(**extra)
        )
        Publicacion.objects.update(estado=Publicacion.Estado.PUBLICADA)
        return respuesta

    def test_consulta_con_carrera(self, client, estudiante, publicada):
        client.force_login(estudiante)
        html = client.get(self.URL).content.decode()
        assert "Ninguno / General" in html
        assert f'data-instituto="{publicada.instituto_id}"' in html
        assert self._publicar(client, carrera=publicada.pk).status_code == 302
        publicacion = Publicacion.objects.get()
        assert publicacion.carrera == publicada
        html = client.get(self.URL).content.decode()
        for nombre in (publicada.nombre, publicada.instituto.nombre):
            assert f'href="?q={quote(nombre)}&orden=recientes"' in html

    def test_opciones_del_catalogo_activo(self, client, estudiante,
                                          publicada):
        sin_oferta = Instituto.objects.create(
            nombre="Solo Borradores", gestion="privada"
        )
        Carrera.objects.create(
            instituto=sin_oferta, nombre="Carrera cruda",
            fuente=publicada.fuente,
        )
        client.force_login(estudiante)
        form = client.get(self.URL).context["form"]
        institutos = str(form["instituto"])
        assert institutos.count("data-con-oferta") == 1
        assert (
            f'<option value="{publicada.instituto_id}" data-con-oferta>'
            in institutos
        )
        carreras = str(form["carrera"])
        assert "Carrera cruda" not in carreras
        assert f">{publicada.nombre}</option>" in carreras  # sin instituto

        # Para una consulta no vale; para una reseña, sí.
        respuesta = self._publicar(client, instituto=sin_oferta.pk)
        assert respuesta.status_code == 400
        assert "instituto" in respuesta.context["form"].errors
        assert self._publicar(
            client, tipo="resena", categoria="", puntaje="4",
            instituto=sin_oferta.pk,
        ).status_code == 302

    def test_consulta_sin_vincular(self, client, estudiante):
        client.force_login(estudiante)
        self._publicar(client, carrera="", instituto="")
        publicacion = Publicacion.objects.get()
        assert publicacion.carrera is None and publicacion.instituto is None
        assert "Ver publicaciones sobre" not in (
            client.get(self.URL).content.decode()
        )

    def test_no_se_elige_una_carrera_sin_publicar(self, client, estudiante,
                                                  carrera):
        client.force_login(estudiante)
        assert self._publicar(client, carrera=carrera.pk).status_code == 400
        assert not Publicacion.objects.exists()

    def test_buscar_por_carrera(self, client, estudiante, publicada):
        client.force_login(estudiante)
        self._publicar(client, titulo="Vinculada", carrera=publicada.pk)
        self._publicar(client, titulo="Suelta")
        pagina = client.get(self.URL, {"q": publicada.nombre}).context[
            "pagina"]
        assert [p.titulo for p in pagina] == ["Vinculada"]

    @pytest.mark.parametrize("filtros, esperada", [
        ({"q": "noche"}, ""),
        ({"q": "noche", "categoria": "cursada", "orden": "votadas",
          "page": "2"}, "?categoria=cursada&orden=votadas"),
    ])
    def test_limpiar_busqueda_conserva_los_filtros(self, client, filtros,
                                                   esperada):
        respuesta = client.get(self.URL, filtros)
        assert respuesta.context["url_sin_busqueda"] == self.URL + esperada
        assert 'title="Limpiar búsqueda" hidden' not in (
            respuesta.content.decode()
        )

    def test_sin_busqueda_no_se_ve_el_boton_de_limpiar(self, client):
        assert 'title="Limpiar búsqueda" hidden' in (
            client.get(self.URL).content.decode()
        )

    def test_temas_filtran_y_se_quitan(self, client, estudiante):
        client.force_login(estudiante)
        self._publicar(client, titulo="Enfermería de noche")
        self._publicar(client, titulo="Otra cosa")

        def tema(filtros):
            contexto = client.get(self.URL, filtros).context
            return contexto, next(
                t for t in contexto["temas"] if t["nombre"] == "Enfermería"
            )

        contexto, chip = tema({"categoria": "cursada", "orden": "votadas"})
        assert len(contexto["pagina"]) == 2 and not chip["activo"]
        contexto = client.get(self.URL + chip["url"]).context
        assert [p.titulo for p in contexto["pagina"]] == [
            "Enfermería de noche"]
        assert (contexto["categoria"], contexto["orden"]) == (
            "cursada", "votadas")
        activo = [t for t in contexto["temas"] if t["activo"]]
        assert [t["nombre"] for t in activo] == ["Enfermería"]
        contexto = client.get(self.URL + activo[0]["url"]).context
        assert contexto["q"] == "" and len(contexto["pagina"]) == 2
        assert tema({"q": "enfermeria"})[1]["activo"]  # escrito a mano


class FotoAutorTests:
    @pytest.fixture
    def publicacion(self, estudiante, administradora):
        publicacion = Publicacion.objects.create(
            autor=estudiante, tipo="consulta", categoria="cursada",
            relacion="aspirante", titulo="Pregunta", texto=TEXTO,
            estado=Publicacion.Estado.PUBLICADA,
        )
        Respuesta.objects.create(
            publicacion=publicacion, autor=administradora,
            relacion="egresado", texto="Sí, hay.",
            estado=Respuesta.Estado.PUBLICADA,
        )
        return publicacion

    def test_iniciales_sin_foto(self, client, publicacion):
        html = client.get(reverse("web:comunidad")).content.decode()
        assert html.count("data-avatar-autor") == 2
        assert "/comunidad/autores/" not in html

    def test_foto_en_publicacion_y_respuesta(
        self, client, publicacion, estudiante, administradora
    ):
        for usuario in (estudiante, administradora):
            avatar.guardar_bytes(usuario, b"foto")
        html = client.get(reverse("web:comunidad")).content.decode()
        for usuario in (estudiante, administradora):
            ruta = reverse("web:comunidad_foto_autor", args=[usuario.pk])
            assert f'src="{ruta}?v=1"' in html
            respuesta = client.get(ruta)  # sin sesión
            assert respuesta.content == b"foto"
            assert respuesta["Content-Type"] == "image/webp"

    def test_sin_aportes_publicados_no_se_ve(
        self, client, publicacion, estudiante
    ):
        avatar.guardar_bytes(estudiante, b"foto")
        Publicacion.objects.update(estado=Publicacion.Estado.PENDIENTE)
        ruta = reverse("web:comunidad_foto_autor", args=[estudiante.pk])
        assert client.get(ruta).status_code == 404
        client.force_login(estudiante)  # la propia, sí
        assert client.get(ruta).status_code == 200


class PanelTests:
    def test_solo_equipo(self, client, estudiante):
        visitante = client.get(reverse("web:panel"))
        assert visitante.status_code == 302
        assert visitante.url.startswith(reverse("web:ingresar"))
        client.force_login(estudiante)
        respuesta = client.get(reverse("web:panel"))
        assert respuesta.status_code == 302
        assert respuesta.url == reverse("web:inicio")
        # Tampoco puede publicar por POST.
        assert client.post(reverse("web:panel")).url == reverse("web:inicio")

    def test_pestana_oculta_fuera_del_equipo(self, client, estudiante):
        assert "Panel admin" not in client.get("/").content.decode()
        client.force_login(estudiante)
        assert "Panel admin" not in client.get("/").content.decode()

    def test_resumen_y_filtros(self, cliente_admin, carrera, instituto,
                               fuente):
        Carrera.objects.create(instituto=instituto, nombre="Incompleta",
                               fuente=fuente)
        respuesta = cliente_admin.get(reverse("web:panel"))
        assert respuesta.status_code == 200
        assert respuesta.context["resumen"] == {
            "borradores": 2, "publicadas": 0, "incompletas": 1,
        }
        filtrada = cliente_admin.get(reverse("web:panel"),
                                     {"incompletas": "1"})
        assert [c.nombre for c in filtrada.context["pagina"]] == [
            "Incompleta"
        ]
        assert "Panel admin" in respuesta.content.decode()  # pestaña

    def test_publicar_desde_el_panel(self, cliente_admin, carrera,
                                     instituto, fuente, administradora):
        incompleta = Carrera.objects.create(
            instituto=instituto, nombre="Incompleta", fuente=fuente
        )
        respuesta = cliente_admin.post(
            reverse("web:panel"),
            {"carreras": [carrera.pk, incompleta.pk]},
        )
        assert respuesta.status_code == 302
        carrera.refresh_from_db()
        incompleta.refresh_from_db()
        assert carrera.estado == Carrera.Estado.PUBLICADA
        assert carrera.verificado_en is not None
        assert incompleta.estado == Carrera.Estado.BORRADOR
        # Misma auditoría que el Django Admin.
        assert Auditoria.objects.filter(
            entidad="catalogo.Carrera", entidad_id=carrera.pk,
            campo="estado", admin=administradora,
        ).exists()

    def test_publicar_una_fila_ignora_las_marcadas(
        self, cliente_admin, carrera, instituto, area, fuente
    ):
        otra = Carrera.objects.create(
            instituto=instituto, area=area, nombre="Enfermería",
            titulo="Enfermero/a", duracion_anios=3, fuente=fuente,
        )
        cliente_admin.post(
            reverse("web:panel"),
            {"carreras": [otra.pk], "publicar_una": carrera.pk},
        )
        carrera.refresh_from_db()
        otra.refresh_from_db()
        assert carrera.estado == Carrera.Estado.PUBLICADA
        assert otra.estado == Carrera.Estado.BORRADOR
        respuesta = cliente_admin.get(reverse("web:panel"),
                                      {"estado": "publicada"})
        assert respuesta.context["resumen"]["publicadas"] == 1
        assert [c.pk for c in respuesta.context["pagina"]] == [carrera.pk]

    @pytest.mark.parametrize(
        "orden, esperado",
        [("nombre", ["Analista de Sistemas", "Zoología"]),
         ("-nombre", ["Zoología", "Analista de Sistemas"])],
    )
    def test_orden_alfabetico(self, cliente_admin, carrera, instituto,
                              fuente, orden, esperado):
        Carrera.objects.create(instituto=instituto, nombre="Zoología",
                               fuente=fuente)
        respuesta = cliente_admin.get(reverse("web:panel"), {"orden": orden})
        assert [c.nombre for c in respuesta.context["pagina"]] == esperado
