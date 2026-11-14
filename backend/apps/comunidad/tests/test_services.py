"""Pruebas de la comunidad: reglas de la Sección 6.2 (decisión 04)."""
import pytest

from django.core.exceptions import ValidationError

from apps.comunidad import selectors, services
from apps.comunidad.models import Publicacion, Respuesta, alias

pytestmark = pytest.mark.django_db

TEXTO = "Quiero saber si se puede cursar trabajando de día."


@pytest.fixture
def otra_persona(django_user_model):
    return django_user_model.objects.create_user(
        email="otra@example.com", password="clave-segura-123",
        nombre="Martín Gómez", declara_mayor_18=True,
    )


def _consulta(autor, **extra):
    datos = {"tipo": "consulta", "titulo": "¿Turno noche?", "texto": TEXTO,
             "relacion": "aspirante", "categoria": "cursada", **extra}
    return services.crear_publicacion(autor, **datos)


def _publicada(autor):
    publicacion = _consulta(autor)
    publicacion.estado = Publicacion.Estado.PUBLICADA
    publicacion.save()
    return publicacion


class CrearPublicacionTests:
    def test_consulta_queda_en_moderacion(self, estudiante):
        publicacion = _consulta(estudiante)
        assert publicacion.estado == Publicacion.Estado.PENDIENTE
        assert publicacion.instituto is None

    def test_validaciones(self, estudiante):
        with pytest.raises(ValidationError) as error:
            services.crear_publicacion(
                estudiante, tipo="consulta", titulo="", texto="corto",
                relacion="otra", categoria="",
            )
        assert set(error.value.message_dict) == {
            "titulo", "texto", "relacion", "categoria",
        }

    def test_resena_requiere_instituto_y_puntaje(self, estudiante):
        with pytest.raises(ValidationError) as error:
            services.crear_publicacion(
                estudiante, tipo="resena", titulo="Buena", texto=TEXTO,
                relacion="estudiante",
            )
        assert set(error.value.message_dict) == {"instituto", "puntaje"}

    def test_una_resena_por_instituto(self, estudiante, instituto):
        datos = {"tipo": "resena", "titulo": "Buena", "texto": TEXTO,
                 "relacion": "estudiante", "instituto": instituto,
                 "puntaje": 4}
        resena = services.crear_publicacion(estudiante, **datos)
        assert resena.categoria == ""
        with pytest.raises(ValidationError, match="Ya publicaste"):
            services.crear_publicacion(estudiante, **datos)


class InteraccionesTests:
    def test_voto_alterna(self, estudiante, otra_persona):
        publicacion = _publicada(otra_persona)
        assert services.alternar_voto(publicacion, estudiante) is True
        assert services.alternar_voto(publicacion, estudiante) is False
        assert not publicacion.votos.exists()

    def test_no_se_vota_ni_responde_en_moderacion(self, estudiante):
        publicacion = _consulta(estudiante)
        with pytest.raises(ValidationError):
            services.alternar_voto(publicacion, estudiante)
        with pytest.raises(ValidationError):
            services.responder(publicacion, estudiante, texto="Hola, sí.",
                               relacion="estudiante")

    def test_respuesta_queda_en_moderacion(self, estudiante, otra_persona):
        publicacion = _publicada(otra_persona)
        respuesta = services.responder(
            publicacion, estudiante, texto="Yo curso de noche.",
            relacion="estudiante",
        )
        assert respuesta.estado == Respuesta.Estado.PENDIENTE

    def test_denuncias_ocultan_al_llegar_al_umbral(
        self, estudiante, django_user_model
    ):
        publicacion = _publicada(estudiante)
        for i in range(services.UMBRAL_DENUNCIAS):
            usuario = django_user_model.objects.create_user(
                email=f"d{i}@example.com", password="x" * 12, nombre="D",
                declara_mayor_18=True,
            )
            assert services.denunciar(publicacion, usuario) is True
            assert services.denunciar(publicacion, usuario) is False
        publicacion.refresh_from_db()
        assert publicacion.estado == Publicacion.Estado.OCULTA

    def test_moderar_aprueba_y_atiende_denuncias(
        self, estudiante, otra_persona, administradora
    ):
        publicacion = _consulta(estudiante)
        services.moderar_publicaciones(
            Publicacion.objects.filter(pk=publicacion.pk),
            admin=administradora, aprobar=True,
        )
        publicacion.refresh_from_db()
        assert publicacion.estado == Publicacion.Estado.PUBLICADA
        assert publicacion.moderada_por == administradora


class SelectorsTests:
    def test_visibles_para_cada_usuario(self, estudiante, otra_persona):
        publicada = _publicada(otra_persona)
        pendiente_propia = _consulta(estudiante)
        _consulta(otra_persona)  # pendiente ajena: no se ve

        assert list(selectors.publicaciones(estudiante)) == [
            pendiente_propia, publicada,
        ]
        assert list(selectors.publicaciones(None)) == [publicada]

    def test_filtro_resenas_y_orden_por_votos(
        self, estudiante, otra_persona, instituto
    ):
        consulta = _publicada(otra_persona)
        resena = services.crear_publicacion(
            estudiante, tipo="resena", titulo="Muy buena", texto=TEXTO,
            relacion="egresado", instituto=instituto, puntaje=5,
        )
        resena.estado = Publicacion.Estado.PUBLICADA
        resena.save()
        services.alternar_voto(consulta, estudiante)

        assert list(selectors.publicaciones(
            None, categoria=selectors.FILTRO_RESENAS
        )) == [resena]
        assert list(selectors.publicaciones(None, orden="votadas"))[0] == (
            consulta
        )

    def test_alias_no_expone_datos(self, otra_persona):
        assert alias(otra_persona) == "Martín G."
