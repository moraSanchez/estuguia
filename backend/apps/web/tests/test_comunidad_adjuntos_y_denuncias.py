"""Comunidad en el sitio: adjuntos y denuncias con motivo."""
from io import BytesIO

import pytest
from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.comunidad import adjuntos, services
from apps.comunidad.models import AdjuntoPublicacion, Denuncia, Publicacion

pytestmark = pytest.mark.django_db

LISTA = reverse("web:comunidad")
PUBLICAR = reverse("web:comunidad_publicar")
PDF = b"%PDF-1.4\n%%EOF"
Estado = Publicacion.Estado


def pdf(nombre="Resumen unidad 1.pdf", contenido=PDF):
    return SimpleUploadedFile(nombre, contenido, "application/pdf")


def imagen(nombre="foto.jpg", formato="JPEG", lados=(2400, 1200)):
    salida = BytesIO()
    exif = Image.Exif()
    exif[0x010E] = "dato privado"
    Image.new("RGB", lados, "red").save(salida, formato, exif=exif)
    return SimpleUploadedFile(nombre, salida.getvalue(), "image/jpeg")


def datos(**extra):
    return {"tipo": "consulta", "categoria": "cursada", "titulo": "Apuntes",
            "texto": "Comparto.", "relacion": "estudiante", **extra}


def ruta(adjunto):
    return reverse("web:comunidad_adjunto", args=[adjunto.pk])


class AdjuntosTests:
    @pytest.fixture
    def con_pdf(self, client, estudiante):
        client.force_login(estudiante)
        client.post(PUBLICAR, datos(adjunto=pdf()))
        return Publicacion.objects.get()

    def test_pdf(self, client, con_pdf):
        adjunto = con_pdf.adjunto
        client.logout()
        html = client.get(LISTA).content.decode()
        assert ruta(adjunto) in html and "Resumen unidad 1.pdf" in html
        assert "Ver / descargar resumen (PDF)" in html
        respuesta = client.get(ruta(adjunto))
        assert respuesta.content == PDF
        assert respuesta["Content-Type"] == "application/pdf"
        assert respuesta["Content-Disposition"] == (
            'inline; filename="Resumen unidad 1.pdf"')
        assert respuesta["X-Content-Type-Options"] == "nosniff"

    def test_imagen_reducida_y_sin_metadatos(self, client, estudiante):
        client.force_login(estudiante)
        client.post(PUBLICAR, datos(adjunto=imagen()))
        adjunto = AdjuntoPublicacion.objects.get()
        assert (adjunto.nombre, adjunto.tipo_contenido) == (
            "foto.webp", "image/webp")
        guardada = Image.open(BytesIO(bytes(adjunto.contenido)))
        assert guardada.size == (1600, 800) and not guardada.getexif()
        assert f'<img src="{ruta(adjunto)}"' in (
            client.get(LISTA).content.decode())

    @pytest.mark.parametrize("archivo", [
        pdf("virus.exe"), pdf("pagina.html", b"<script>alert(1)</script>"),
        pdf("falso.pdf", b"<script>alert(1)</script>"),
        SimpleUploadedFile("falsa.png", b"no es una imagen"),
        imagen("gif.png", "GIF", (5, 5)),
    ], ids=lambda archivo: archivo.name)
    def test_archivos_no_admitidos(self, client, estudiante, archivo):
        client.force_login(estudiante)
        archivo.seek(0)
        respuesta = client.post(PUBLICAR, datos(adjunto=archivo))
        assert respuesta.status_code == 400
        assert "adjunto" in respuesta.context["form"].errors
        assert not Publicacion.objects.exists()

    def test_tamanio_maximo(self, client, estudiante, monkeypatch):
        assert adjuntos.TAMANIO_MAXIMO == 10 * 1024 * 1024
        monkeypatch.setattr(adjuntos, "TAMANIO_MAXIMO", len(PDF) - 1)
        client.force_login(estudiante)
        respuesta = client.post(PUBLICAR, datos(adjunto=pdf()))
        assert respuesta.context["form"].errors["adjunto"] == [
            adjuntos.MUY_PESADO]

    @pytest.mark.parametrize("estado", [Estado.OCULTA, Estado.RECHAZADA])
    def test_lo_que_no_se_ve_no_se_descarga(self, client, con_pdf, estado,
                                            administradora):
        Publicacion.objects.update(estado=estado)
        client.logout()
        assert client.get(ruta(con_pdf.adjunto)).status_code == 404
        client.force_login(administradora)  # el equipo sí, para moderar
        assert client.get(ruta(con_pdf.adjunto)).status_code == 200
        panel = client.get(reverse("web:panel_moderacion"), {
            "filtro": "ocultas" if estado == Estado.OCULTA else "rechazadas"})
        assert ruta(con_pdf.adjunto) in panel.content.decode()

    def test_editar_conserva_reemplaza_y_quita(self, client, con_pdf):
        editar = reverse("web:comunidad_editar", args=[con_pdf.pk])
        original = con_pdf.adjunto
        assert original.nombre in client.get(editar).content.decode()
        client.post(editar, datos(titulo="Otro"))
        assert AdjuntoPublicacion.objects.get() == original
        client.post(editar, datos(titulo="Otro", adjunto=pdf("nuevo.pdf")))
        nuevo = AdjuntoPublicacion.objects.get()
        assert nuevo.nombre == "nuevo.pdf" and nuevo.pk != original.pk
        client.post(editar, datos(titulo="Otro", quitar_adjunto="on"))
        assert not AdjuntoPublicacion.objects.exists()
        con_pdf.refresh_from_db()
        assert con_pdf.estado == Estado.PUBLICADA

    def test_listar_no_lee_los_archivos(self, client, con_pdf):
        publicacion = client.get(LISTA).context["pagina"][0]
        assert "contenido" in publicacion.adjunto.get_deferred_fields()


class DenunciarTests:
    @pytest.fixture
    def publicacion(self, administradora):
        return Publicacion.objects.create(
            autor=administradora, tipo="consulta", categoria="cursada",
            relacion="egresado", titulo="Ajena", texto="Texto.",
            estado=Estado.PUBLICADA,
        )

    @pytest.fixture
    def denunciar(self, publicacion):
        return reverse("web:comunidad_denunciar", args=[publicacion.pk])

    def test_opcion_en_el_menu(self, client, denunciar, estudiante,
                               administradora):
        ingresar = (f"{reverse('web:ingresar')}?next=/comunidad/"
                    "%23publicacion-")
        assert ingresar in client.get(LISTA).content.decode()

        def aparece():
            html = client.get(LISTA).content.decode()
            return f'data-denunciar="{denunciar}"' in html

        assert not aparece()
        client.force_login(estudiante)
        assert aparece()
        assert ingresar not in client.get(LISTA).content.decode()
        client.force_login(administradora)  # es quien la escribió
        assert not aparece()
        assert client.post(
            denunciar, {"motivo": services.MOTIVOS_DENUNCIA[0]}
        ).status_code == 404

    def test_llega_al_panel_con_su_motivo(self, client, publicacion,
                                          denunciar, estudiante,
                                          administradora):
        client.force_login(estudiante)
        respuesta = client.post(denunciar, {
            "motivo": "Insultos o agresión", "detalle": " En el título. ",
        }, follow=True)
        html = respuesta.content.decode()
        assert "data-mensaje" not in html  # lo muestra el menú
        assert "Ya la denunciaste" in html and denunciar not in html
        denuncia = Denuncia.objects.get()
        assert denuncia.motivo == "Insultos o agresión: En el título."
        assert denuncia.usuario == estudiante and not denuncia.revisada
        publicacion.refresh_from_db()
        assert publicacion.estado == Estado.PUBLICADA

        client.force_login(administradora)
        panel = client.get(reverse("web:panel_moderacion"),
                           {"filtro": "denunciadas"}).content.decode()
        assert "Ajena" in panel and denuncia.motivo in panel

    def test_acciones_sin_carteles(self, client, estudiante, publicacion):
        client.force_login(estudiante)
        propia = Publicacion.objects.create(
            autor=estudiante, tipo="consulta", categoria="cursada",
            relacion="egresado", titulo="Mía", texto="Texto.",
            estado=Estado.PUBLICADA,
        )
        for accion, pk in (("guardar", publicacion.pk),
                           ("guardar", publicacion.pk),
                           ("editar", propia.pk), ("eliminar", propia.pk)):
            respuesta = client.post(
                reverse(f"web:comunidad_{accion}", args=[pk]),
                datos(titulo="Cambiada"), follow=True,
            )
            assert respuesta.status_code == 200
            assert "data-mensaje" not in respuesta.content.decode()

    @pytest.mark.parametrize("motivo", ["", "Porque sí"])
    def test_motivo_de_la_lista(self, client, denunciar, estudiante, motivo):
        client.force_login(estudiante)
        client.post(denunciar, {"motivo": motivo})
        assert not Denuncia.objects.exists()
