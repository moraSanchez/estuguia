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
