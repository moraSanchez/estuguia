"""Pruebas de la comunidad: reglas de la Sección 6.2 (decisión 04)."""
import pytest

from django.core.exceptions import PermissionDenied, ValidationError

from apps.comunidad import selectors, services
from apps.comunidad.models import (
    Publicacion,
    PublicacionGuardada,
    Respuesta,
    alias,
)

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


class GestionarPropiaTests:
    NUEVO = {"titulo": "¿Turno tarde?", "texto": TEXTO + " Gracias.",
             "categoria": "inscripcion"}

    def test_editar_se_ve_al_instante(self, estudiante, administradora):
        publicacion = _consulta(estudiante)
        services.moderar_publicaciones(
            Publicacion.objects.all(), admin=administradora, aprobar=True
        )
        assert services.editar_publicacion(
            publicacion, estudiante, **self.NUEVO
        )
        publicacion.refresh_from_db()
        assert publicacion.titulo == "¿Turno tarde?"
        assert publicacion.categoria == "inscripcion"
        assert publicacion.texto.endswith("Gracias.")
        assert publicacion.estado == Publicacion.Estado.PUBLICADA
        assert publicacion.moderada_por is None

    def test_sin_cambios_sigue_publicada(self, estudiante):
        publicacion = _publicada(estudiante)
        assert not services.editar_publicacion(
            publicacion, estudiante, titulo=f" {publicacion.titulo} ",
            texto=publicacion.texto, categoria=publicacion.categoria,
        )
        publicacion.refresh_from_db()
        assert publicacion.estado == Publicacion.Estado.PUBLICADA

    def test_validaciones(self, estudiante):
        publicacion = _publicada(estudiante)
        with pytest.raises(ValidationError) as error:
            services.editar_publicacion(
                publicacion, estudiante, titulo=" ", texto=" ",
                categoria="otra",
            )
        assert set(error.value.message_dict) == {
            "titulo", "texto", "categoria",
        }

    def test_resena_conserva_instituto_y_puntaje(self, estudiante, instituto):
        resena = services.crear_publicacion(
            estudiante, tipo="resena", titulo="Buena", texto=TEXTO,
            relacion="estudiante", instituto=instituto, puntaje=4,
        )
        services.editar_publicacion(resena, estudiante, **self.NUEVO)
        resena.refresh_from_db()
        assert (resena.titulo, resena.categoria) == ("¿Turno tarde?", "")
        assert (resena.instituto, resena.puntaje) == (instituto, 4)

    def test_otra_persona_no_puede(self, estudiante, otra_persona):
        publicacion = _publicada(estudiante)
        with pytest.raises(PermissionDenied):
            services.editar_publicacion(
                publicacion, otra_persona, **self.NUEVO
            )
        with pytest.raises(PermissionDenied):
            services.eliminar_propia(publicacion, otra_persona)
        publicacion.refresh_from_db()
        assert publicacion.titulo == "¿Turno noche?"

    @pytest.mark.parametrize("estado", ["oculta", "rechazada"])
    def test_lo_moderado_lo_resuelve_el_equipo(self, estudiante, estado):
        publicacion = _consulta(estudiante)
        Publicacion.objects.update(estado=estado)
        with pytest.raises(PermissionDenied):
            services.editar_publicacion(
                publicacion, estudiante, **self.NUEVO
            )
        with pytest.raises(PermissionDenied):
            services.eliminar_propia(publicacion, estudiante)

    def test_eliminar(self, estudiante, otra_persona):
        publicacion = _publicada(estudiante)
        services.responder(publicacion, otra_persona,
                           texto="Sí, hay.", relacion="egresado")
        services.eliminar_propia(publicacion, estudiante)
        assert not Publicacion.objects.exists()
        assert not Respuesta.objects.exists()


class GuardadasTests:
    def test_guardar_y_quitar(self, estudiante, otra_persona):
        publicacion = _publicada(otra_persona)
        assert services.alternar_guardada(publicacion, estudiante) is True
        assert selectors.marcas(
            selectors.publicaciones(estudiante)
        )["guardadas"] == {
            publicacion.pk
        }
        assert services.alternar_guardada(publicacion, estudiante) is False
        assert not PublicacionGuardada.objects.exists()

    def test_cada_quien_ve_las_suyas_y_visibles(self, estudiante,
                                                otra_persona):
        guardada, otra = _publicada(otra_persona), _publicada(otra_persona)
        services.alternar_guardada(guardada, estudiante)
        services.alternar_guardada(guardada, otra_persona)
        services.alternar_guardada(otra, otra_persona)

        def guardadas():
            return list(
                selectors.publicaciones(estudiante, solo_guardadas=True)
            )

        assert guardadas() == [guardada]
        # Si el equipo la oculta, deja de verse también acá.
        Publicacion.objects.update(estado=Publicacion.Estado.OCULTA)
        assert guardadas() == []


class CrearPublicacionTests:
    def test_publicar_al_instante_y_sin_minimo(self, estudiante):
        publicacion = _consulta(estudiante, texto="Sí?", publicar=True)
        assert publicacion.estado == Publicacion.Estado.PUBLICADA
        assert list(selectors.publicaciones()) == [publicacion]

    def test_minimo_opcional(self, estudiante):
        with pytest.raises(ValidationError) as error:
            _consulta(estudiante, texto="corto", minimo_texto=20)
        assert set(error.value.message_dict) == {"texto"}

    def test_consulta_queda_en_moderacion(self, estudiante):
        publicacion = _consulta(estudiante)
        assert publicacion.estado == Publicacion.Estado.PENDIENTE
        assert publicacion.instituto is None

    def test_validaciones(self, estudiante):
        with pytest.raises(ValidationError) as error:
            services.crear_publicacion(
                estudiante, tipo="consulta", titulo="", texto=" ",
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

    def test_respuesta_se_publica_sin_moderacion(self, estudiante,
                                                 otra_persona):
        publicacion = _publicada(otra_persona)
        respuesta = services.responder(
            publicacion, estudiante, texto="Yo curso de noche.",
            relacion="estudiante",
        )
        assert respuesta.estado == Respuesta.Estado.PUBLICADA
        assert Respuesta._meta.get_field("estado").default == (
            Respuesta.Estado.PUBLICADA
        )
        assert not selectors.respuestas_pendientes().exists()

    def test_respuesta_denunciada_va_al_panel(self, estudiante,
                                              otra_persona):
        publicacion = _publicada(otra_persona)
        respuesta = services.responder(
            publicacion, estudiante, texto="Yo curso de noche.",
            relacion="estudiante",
        )
        services.denunciar_respuesta(respuesta, otra_persona, motivo="spam")
        respuesta.refresh_from_db()
        assert respuesta.estado == Respuesta.Estado.PUBLICADA
        assert list(selectors.respuestas_pendientes()) == [respuesta]

    def test_editar_respuesta_no_la_manda_a_moderacion(self, estudiante,
                                                       otra_persona):
        publicacion = _publicada(otra_persona)
        respuesta = services.responder(
            publicacion, estudiante, texto="Yo curso de noche.",
            relacion="estudiante",
        )
        services.editar_respuesta(respuesta, estudiante,
                                  texto="Curso de noche, sí.")
        respuesta.refresh_from_db()
        assert respuesta.estado == Respuesta.Estado.PUBLICADA
        assert not selectors.respuestas_pendientes().exists()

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


class VincularYBuscarTests:
    def _otro_instituto(self, instituto, nombre):
        return type(instituto).objects.create(
            nombre=nombre, gestion=instituto.gestion,
        )

    def _titulos(self, texto, **filtros):
        return set(
            selectors.publicaciones(texto=texto, **filtros)
            .values_list("titulo", flat=True)
        )

    def _publicar(self, autor, titulo, **extra):
        publicacion = _consulta(autor, titulo=titulo, **extra)
        publicacion.estado = Publicacion.Estado.PUBLICADA
        publicacion.save()
        return publicacion

    def test_la_carrera_trae_su_instituto(self, estudiante, carrera):
        publicacion = _consulta(estudiante, carrera=carrera)
        assert publicacion.carrera == carrera
        assert publicacion.instituto == carrera.instituto

    def test_vincular_es_opcional(self, estudiante, instituto):
        assert _consulta(estudiante).instituto is None
        solo_instituto = _consulta(estudiante, instituto=instituto)
        assert solo_instituto.instituto == instituto
        assert solo_instituto.carrera is None

    def test_carrera_de_otro_instituto(self, estudiante, carrera, instituto):
        otro = self._otro_instituto(instituto, "Otro Instituto")
        with pytest.raises(ValidationError) as error:
            _consulta(estudiante, carrera=carrera, instituto=otro)
        assert error.value.message_dict == {
            "carrera": [services.CARRERA_DE_OTRO_INSTITUTO]
        }

    def test_la_resena_no_lleva_carrera(self, estudiante, carrera):
        resena = services.crear_publicacion(
            estudiante, tipo="resena", titulo="Muy buena", texto=TEXTO,
            relacion="egresado", instituto=carrera.instituto, puntaje=5,
            carrera=carrera,
        )
        assert resena.carrera is None

    def test_si_se_borra_la_carrera_queda_la_consulta(self, estudiante,
                                                      carrera):
        publicacion = _consulta(estudiante, carrera=carrera)
        carrera.delete()
        publicacion.refresh_from_db()
        assert publicacion.carrera is None

    def test_busca_por_carrera_e_instituto(self, estudiante, carrera):
        self._publicar(estudiante, "Vinculada", carrera=carrera)
        self._publicar(estudiante, "Suelta")
        assert self._titulos(carrera.nombre) == {"Vinculada"}
        assert self._titulos(carrera.instituto.nombre) == {"Vinculada"}

    def test_busca_sin_tildes_ni_mayusculas(self, estudiante):
        self._publicar(estudiante, "Enfermería de noche")
        assert self._titulos("ENFERMERIA") == {"Enfermería de noche"}
        assert self._titulos("enfermería nóche") == {"Enfermería de noche"}

    def test_nombre_completo_del_instituto(self, estudiante, instituto):
        """Más de cinco palabras, y «N° 11» no trae lo de «N° 110»."""
        base = "Instituto Superior de Formación Docente N° 11"
        for nombre in (base, f"{base}0"):
            self._publicar(
                estudiante, nombre[-4:].strip(),
                instituto=self._otro_instituto(instituto, nombre),
            )
        assert self._titulos(base) == {"° 11"}
        assert self._titulos("formacion docente") == {"° 11", "110"}

    def test_busca_por_categoria(self, estudiante):
        self._publicar(estudiante, "Historia", categoria="profesorados")
        self._publicar(estudiante, "Otra")
        assert self._titulos("Profesorados") == {"Historia"}
        assert self._titulos("Profesorados", categoria="cursada") == set()
