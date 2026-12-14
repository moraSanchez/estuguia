"""API de «Mi perfil» para la app (Bloque 6)."""
import io
import json
import zipfile

import pytest
from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.cuentas.models import AvatarUsuario, Usuario
from apps.vocacional.models import TestResultado

pytestmark = pytest.mark.django_db


def url(nombre):
    return reverse(f"api:perfil:{nombre}")


def imagen(formato="PNG", lado=40):
    salida = io.BytesIO()
    Image.new("RGB", (lado, lado), (37, 99, 235)).save(salida, format=formato)
    return SimpleUploadedFile(f"foto.{formato.lower()}", salida.getvalue(),
                              content_type=f"image/{formato.lower()}")


@pytest.mark.parametrize("nombre", ["opciones", "foto", "mis_datos"])
def test_pide_sesion(api, nombre):
    assert api.get(url(nombre)).status_code == 401


class EditarPerfilTests:
    def test_campos_nuevos(self, api_logueada, estudiante):
        datos = api_logueada.get(url("detalle")).json()
        assert datos["nombre_visible"] == ""
        assert datos["rango_etario"] == ""
        assert datos["avatar_version"] == 0
        assert datos["es_equipo"] is False
        assert datos["puede_eliminarse"] is True

    def test_nombre_visible_y_rango(self, api_logueada, estudiante):
        respuesta = api_logueada.patch(
            url("detalle"),
            {"nombre_visible": "  Luna   Sol ", "rango_etario": "21-24"},
            format="json",
        )
        assert respuesta.status_code == 200
        estudiante.refresh_from_db()
        assert estudiante.nombre_visible == "Luna Sol"
        assert estudiante.rango_etario == "21-24"
        assert respuesta.json()["nombre_para_mostrar"] == "Luna Sol"

    def test_rango_vacio_y_desconocido(self, api_logueada, estudiante):
        api_logueada.patch(url("detalle"), {"rango_etario": "21-24"},
                           format="json")
        api_logueada.patch(url("detalle"), {"rango_etario": ""},
                           format="json")
        estudiante.refresh_from_db()
        assert estudiante.rango_etario == ""
        respuesta = api_logueada.patch(url("detalle"),
                                       {"rango_etario": "99"}, format="json")
        assert respuesta.status_code == 400 and "rango_etario" in (
            respuesta.json())

    def test_equipo_no_puede_eliminarse(self, api, estudiante):
        estudiante.is_staff = True
        estudiante.save()
        api.force_authenticate(user=estudiante)
        datos = api.get(url("detalle")).json()
        assert datos["es_equipo"] is True
        assert datos["puede_eliminarse"] is False


def test_opciones(api_logueada, localidad, area):
    datos = api_logueada.get(url("opciones")).json()
    assert [z["id"] for z in datos["localidades"]] == [localidad.pk]
    assert [a["id"] for a in datos["areas"]] == [area.pk]
    assert datos["rangos_etarios"][0] == {"valor": "18-20",
                                          "etiqueta": "18 a 20 años"}
    assert datos["max_areas_interes"] == 10
    assert datos["frase_confirmacion"] == "ELIMINAR"


class FotoTests:
    def test_subir_ver_y_quitar(self, api_logueada, estudiante):
        assert api_logueada.get(url("foto")).status_code == 404
        respuesta = api_logueada.put(url("foto"), {"foto": imagen()},
                                     format="multipart")
        assert respuesta.status_code == 200
        assert respuesta.json()["tiene_avatar"] is True
        assert respuesta.json()["avatar_version"] == 1

        foto = api_logueada.get(url("foto"))
        assert foto.status_code == 200
        assert foto["Content-Type"] == "image/webp"
        assert Image.open(io.BytesIO(foto.content)).size == (256, 256)

        respuesta = api_logueada.delete(url("foto"))
        assert respuesta.json()["tiene_avatar"] is False
        assert not AvatarUsuario.objects.exists()

    def test_archivo_que_no_es_imagen(self, api_logueada):
        archivo = SimpleUploadedFile("foto.png", b"no soy una imagen",
                                     content_type="image/png")
        respuesta = api_logueada.put(url("foto"), {"foto": archivo},
                                     format="multipart")
        assert respuesta.status_code == 400
        assert respuesta.json() == {
            "detail": "El archivo no es una imagen válida.",
            "code": "foto_invalida",
        }

    def test_formato_no_admitido(self, api_logueada):
        respuesta = api_logueada.put(url("foto"), {"foto": imagen("BMP")},
                                     format="multipart")
        assert respuesta.status_code == 400
        assert respuesta.json()["detail"].startswith("Formato no admitido")

    def test_sin_archivo(self, api_logueada):
        respuesta = api_logueada.put(url("foto"), {}, format="multipart")
        assert respuesta.status_code == 400

    def test_solo_la_propia(self, api, estudiante, django_user_model):
        api.force_authenticate(user=estudiante)
        api.put(url("foto"), {"foto": imagen()}, format="multipart")
        otra = django_user_model.objects.create_user(
            email="otra@example.com", password="clave-segura-123",
            nombre="Sol", declara_mayor_18=True,
        )
        api.force_authenticate(user=otra)
        assert api.get(url("foto")).status_code == 404


class MisDatosTests:
    def test_json(self, api_logueada, estudiante):
        respuesta = api_logueada.get(url("mis_datos"), {"formato": "json"})
        assert respuesta.status_code == 200
        assert respuesta["Content-Type"] == "application/json"
        assert "estuguia-mis-datos-" in respuesta["Content-Disposition"]
        datos = json.loads(respuesta.content)
        assert datos["perfil"]["email"] == estudiante.email

    def test_csv_en_zip(self, api_logueada):
        respuesta = api_logueada.get(url("mis_datos"), {"formato": "csv"})
        assert respuesta["Content-Type"] == "application/zip"
        nombres = zipfile.ZipFile(io.BytesIO(respuesta.content)).namelist()
        assert "perfil.csv" in nombres and "favoritos.csv" in nombres

    def test_formato_desconocido_usa_json(self, api_logueada):
        respuesta = api_logueada.get(url("mis_datos"), {"formato": "pdf"})
        assert respuesta["Content-Type"] == "application/json"


class EliminarCuentaTests:
    def eliminar(self, api, **datos):
        return api.post(url("eliminar_cuenta"), datos, format="json")

    def test_frase_incorrecta(self, api_logueada, estudiante):
        respuesta = self.eliminar(api_logueada, confirmacion="borrar",
                                  contrasena="clave-segura-123")
        assert respuesta.status_code == 400
        assert respuesta.json() == {
            "detail": "Para confirmar, escribí ELIMINAR en mayúsculas.",
            "code": "cuenta_no_eliminable",
        }
        assert Usuario.objects.filter(pk=estudiante.pk).exists()

    def test_contrasena_incorrecta(self, api_logueada, estudiante):
        respuesta = self.eliminar(api_logueada, confirmacion="ELIMINAR",
                                  contrasena="otra")
        assert respuesta.json()["detail"] == "La contraseña no es correcta."
        assert Usuario.objects.filter(pk=estudiante.pk).exists()

    def test_elimina_con_sus_datos(self, api_logueada, estudiante):
        TestResultado.objects.create(usuario=estudiante, version_test=1,
                                     puntajes={})
        respuesta = self.eliminar(api_logueada, confirmacion="eliminar",
                                  contrasena="clave-segura-123")
        assert respuesta.status_code == 204
        assert not Usuario.objects.filter(pk=estudiante.pk).exists()
        assert not TestResultado.objects.exists()

    def test_cuenta_de_google_sin_contrasena(self, api, estudiante):
        estudiante.set_unusable_password()
        estudiante.save()
        api.force_authenticate(user=estudiante)
        assert self.eliminar(api, confirmacion="ELIMINAR").status_code == 204

    def test_cuenta_del_equipo(self, api, estudiante):
        estudiante.is_staff = True
        estudiante.save()
        api.force_authenticate(user=estudiante)
        respuesta = self.eliminar(api, confirmacion="ELIMINAR",
                                  contrasena="clave-segura-123")
        assert respuesta.status_code == 400
        assert "panel de administración" in respuesta.json()["detail"]
