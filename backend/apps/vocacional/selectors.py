"""Lecturas de la app vocacional."""
from django.db.models import Max

from .models import TestPregunta, TestResultado

# Cuestionario de referencia (2 actividades por dimensión RIASEC), usado
# solo si todavía no se cargó el banco con ``cargar_preguntas_test``.
PREGUNTAS_REFERENCIA = [
    ("R", "Reparar o armar equipos, instalaciones o maquinarias"),
    ("I", "Investigar por qué funcionan las cosas y resolver problemas "
          "lógicos"),
    ("A", "Diseñar piezas visuales o crear contenidos con tu propio estilo"),
    ("S", "Enseñar, acompañar o cuidar a otras personas"),
    ("E", "Organizar un proyecto, liderar un equipo o vender una idea"),
    ("C", "Ordenar información, llevar registros o controlar presupuestos"),
    ("R", "Trabajar con las manos en una cocina, un taller o al aire libre"),
    ("I", "Analizar datos o hacer experimentos para llegar a conclusiones"),
    ("A", "Imaginar ideas originales para comunicar un mensaje"),
    ("S", "Escuchar a alguien y ayudarlo a resolver una situación personal"),
    ("E", "Emprender un negocio propio y tomar decisiones"),
    ("C", "Seguir procedimientos claros para que todo quede prolijo y sin "
          "errores"),
]


def cuestionario():
    """Preguntas de la versión activa más reciente, en orden.

    Devuelve ``(version, preguntas)``; cada pregunta es
    ``{"dim", "texto", "obj"}`` con ``obj`` = TestPregunta, o None si se
    usa el cuestionario de referencia (``version`` = None).
    """
    version = TestPregunta.objects.filter(activa=True).aggregate(
        v=Max("version")
    )["v"]
    if version is None:
        return None, [
            {"dim": dim, "texto": texto, "obj": None}
            for dim, texto in PREGUNTAS_REFERENCIA
        ]
    preguntas = TestPregunta.objects.filter(
        activa=True, version=version
    ).order_by("id")
    return version, [
        {"dim": p.dimension, "texto": p.texto, "obj": p} for p in preguntas
    ]


def preguntas_test():
    """Versión y preguntas para el navegador (sin objetos del ORM)."""
    version, preguntas = cuestionario()
    return version, [
        {"dim": p["dim"], "texto": p["texto"]} for p in preguntas
    ]


def historial(usuario):
    """Resultados completos del usuario, del más reciente al más viejo."""
    return TestResultado.objects.filter(
        usuario=usuario, estado=TestResultado.Estado.COMPLETO
    ).order_by("-fecha")


def resultado_de(usuario, pk):
    return historial(usuario).filter(pk=pk).first()
