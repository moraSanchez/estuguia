"""Escrituras de la app vocacional: límites de IA y resultados del test."""
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import ConsultaIA, TestPregunta, TestRespuesta, TestResultado


def _inicio_del_dia():
    return timezone.localtime().replace(
        hour=0, minute=0, second=0, microsecond=0
    )


def _consultas_de_hoy(usuario, sesion):
    hoy = ConsultaIA.objects.filter(creada_en__gte=_inicio_del_dia())
    if usuario is not None and usuario.is_authenticated:
        return hoy.filter(usuario=usuario)
    return hoy.filter(usuario__isnull=True, sesion=sesion)


def consultas_ia_restantes(usuario, sesion):
    """Devoluciones con IA que le quedan hoy a esta persona.

    Solo cuentan las que salieron bien: si la IA falló, la persona recibió
    la devolución de respaldo y no pierde su cupo. Los intentos fallidos sí
    cuentan para el límite global (cuidan la cuota de la API).
    """
    usadas = _consultas_de_hoy(usuario, sesion).filter(exitosa=True).count()
    return max(settings.IA_LIMITE_TESTS_DIARIOS - usadas, 0)


def puede_usar_ia(usuario, sesion):
    """Hay cupo personal y global para pedir otra devolución con IA."""
    if consultas_ia_restantes(usuario, sesion) <= 0:
        return False
    total_hoy = ConsultaIA.objects.filter(
        creada_en__gte=_inicio_del_dia()
    ).count()
    return total_hoy < settings.IA_LIMITE_GLOBAL_DIARIO


def registrar_consulta_ia(usuario, sesion, devolucion):
    autenticado = usuario is not None and usuario.is_authenticated
    return ConsultaIA.objects.create(
        usuario=usuario if autenticado else None,
        sesion="" if autenticado else sesion,
        modelo=devolucion.modelo,
        exitosa=devolucion.es_ia,
    )


def guardar_resultado(usuario, *, version, preguntas, valores, perfil,
                      preferencias, devolucion):
    """Guarda el test completo en el historial del usuario (RF07).

    ``preguntas`` son los TestPregunta respondidos (None si se usó el
    cuestionario de referencia: entonces no se guardan las respuestas
    individuales, solo los puntajes).
    """
    with transaction.atomic():
        resultado = TestResultado.objects.create(
            usuario=usuario,
            version_test=version or 0,
            puntajes={
                "porcentajes": perfil.puntajes,
                "sumas": perfil.sumas,
                "codigo": perfil.codigo,
                "ranking": perfil.ranking,
            },
            estado=TestResultado.Estado.COMPLETO,
            respuestas_abiertas=preferencias.como_respuestas_abiertas(),
            devolucion_ia=devolucion.a_json(),
        )
        if preguntas and all(isinstance(p, TestPregunta) for p in preguntas):
            TestRespuesta.objects.bulk_create([
                TestRespuesta(resultado=resultado, pregunta=p, valor=v)
                for p, v in zip(preguntas, valores)
            ])
    return resultado


def actualizar_devolucion(resultado, devolucion_json):
    """Guarda la devolución regenerada con IA (el puntaje no cambia)."""
    resultado.devolucion_ia = devolucion_json
    resultado.save(update_fields=["devolucion_ia"])


def borrar_resultado(resultado):
    """El usuario puede borrar su resultado (Sección 6.4)."""
    resultado.delete()


# ---------------------------------------------------------------------
# Responder el test y regenerar el análisis (para la API de la app)
# ---------------------------------------------------------------------
class ErrorTest(Exception):
    """Envío del test rechazado, con el mismo mensaje que la web."""

    def __init__(self, mensaje, codigo):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo


MENSAJE_CUESTIONARIO_ACTUALIZADO = (
    "El cuestionario se actualizó mientras lo respondías. Volvé a empezar, "
    "por favor."
)
MENSAJE_FALTAN_RESPUESTAS = "Faltan respuestas: completá todo el test."


def responder_test(usuario, sesion, *, version, valores, preferencias):
    """Calcula el puntaje con reglas fijas y arma la devolución (RF07).

    ``valores`` son las respuestas (1 a 5) en el orden del cuestionario y
    ``preferencias`` el diccionario de las preguntas abiertas. Con sesión
    iniciada el resultado se guarda en el historial. Devuelve
    ``(puntajes, preferencias, devolucion, resultado o None)``.
    """
    from . import ia, riasec
    from .selectors import cuestionario

    actual, preguntas = cuestionario()
    if version != actual:
        raise ErrorTest(MENSAJE_CUESTIONARIO_ACTUALIZADO,
                        "cuestionario_actualizado")
    if len(valores) != len(preguntas) or not all(
        isinstance(v, int) and 1 <= v <= 5 for v in valores
    ):
        raise ErrorTest(MENSAJE_FALTAN_RESPUESTAS, "faltan_respuestas")

    perfil = riasec.calcular_perfil([p["dim"] for p in preguntas], valores)
    elegidas = ia.Preferencias.desde(preferencias)
    contexto = ia.Contexto.armar(perfil, elegidas)
    usar_ia = puede_usar_ia(usuario, sesion)
    devolucion = ia.generar_devolucion(
        contexto, usar_ia=usar_ia, motivo_sin_ia=ia.MOTIVO_LIMITE
    )
    if usar_ia and devolucion.motivo_respaldo != ia.MOTIVO_SIN_IA:
        registrar_consulta_ia(usuario, sesion, devolucion)

    resultado = None
    if usuario is not None and usuario.is_authenticated:
        resultado = guardar_resultado(
            usuario, version=actual,
            preguntas=[p["obj"] for p in preguntas], valores=valores,
            perfil=perfil, preferencias=elegidas, devolucion=devolucion,
        )
    return perfil.puntajes, elegidas.__dict__, devolucion, resultado


# Resultado de regenerar: (devolución nueva en JSON o None, mensaje, tipo).
REGENERADO = "Listo: actualizamos tu análisis con IA."
SIN_CUPO = ("Por hoy ya usaste tus análisis con IA. Mañana vas a poder "
            "regenerarlo.")
IA_CAIDA = ("La IA no está respondiendo en este momento. Probá de nuevo en "
            "unos minutos.")


def regenerar_devolucion(usuario, sesion, puntajes, devolucion_json,
                         preferencias):
    """Vuelve a pedir el análisis con IA de un resultado sin IA.

    Mantiene las mismas áreas y carreras; el puntaje no cambia. Devuelve
    ``(json nuevo o None, mensaje o "", tipo)`` con los mensajes de la web
    (tipo ``exito`` o ``info``).
    """
    from . import ia
    from .selectors import contexto_guardado

    devolucion = ia.Devolucion.desde_json(devolucion_json)
    if devolucion is None or devolucion.es_ia:
        return None, "", "info"
    if not puede_usar_ia(usuario, sesion):
        return None, SIN_CUPO, "info"
    contexto = contexto_guardado(puntajes, devolucion, preferencias)
    nueva = ia.generar_devolucion(contexto)
    if nueva.motivo_respaldo != ia.MOTIVO_SIN_IA:
        registrar_consulta_ia(usuario, sesion, nueva)
    if not nueva.es_ia:
        return None, IA_CAIDA, "info"
    return nueva.a_json(), REGENERADO, "exito"
