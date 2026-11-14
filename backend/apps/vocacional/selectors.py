"""Lecturas de la app vocacional."""
from django.db.models import Max

from .models import TestPregunta

# Cuestionario de referencia (2 actividades por dimensión RIASEC), usado
# mientras no haya una versión cargada y validada por un/a profesional en
# TestPregunta (Sección 6.3).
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


def preguntas_test():
    """Preguntas de la versión activa más reciente.

    Devuelve ``(version, [{"dim": "R", "texto": "..."}])``. ``version`` es
    ``None`` si se usa el cuestionario de referencia.
    """
    version = TestPregunta.objects.filter(activa=True).aggregate(
        v=Max("version")
    )["v"]
    if version is None:
        return None, [
            {"dim": dim, "texto": texto}
            for dim, texto in PREGUNTAS_REFERENCIA
        ]
    preguntas = TestPregunta.objects.filter(
        activa=True, version=version
    ).order_by("id")
    return version, [
        {"dim": p.dimension, "texto": p.texto} for p in preguntas
    ]
