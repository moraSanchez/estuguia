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


# ---------------------------------------------------------------------
# Test para la app (misma lógica que ``web/views_test.py``)
# ---------------------------------------------------------------------
# Escala de respuesta de cada pregunta.
OPCIONES_ESCALA = [(1, "Nada"), (2, "Poco"), (3, "Algo"), (4, "Bastante"),
                   (5, "Mucho")]

PREGUNTAS_POR_BLOQUE = 4


def bloques_de(preguntas):
    """Preguntas agrupadas en bloques de 4: [[(índice, texto), ...], ...]."""
    numeradas = [(i, p["texto"]) for i, p in enumerate(preguntas)]
    return [
        numeradas[i:i + PREGUNTAS_POR_BLOQUE]
        for i in range(0, len(numeradas), PREGUNTAS_POR_BLOQUE)
    ]


def puntajes_de(resultado):
    """Porcentajes RIASEC guardados (formato nuevo o el anterior)."""
    return resultado.puntajes.get("porcentajes") or resultado.puntajes


def preferencias_guardadas(resultado):
    """Preferencias del test (gustos, qué evitar y cursada) guardadas en
    las respuestas abiertas del resultado."""
    from .ia.contexto import (
        MODALIDADES,
        PREGUNTA_CURSADA,
        PREGUNTA_EVITAR,
        PREGUNTA_GUSTA,
    )

    preferencias = {}
    inversa = {e.lower(): v for v, e in MODALIDADES}
    for fila in resultado.respuestas_abiertas or []:
        pregunta = fila.get("pregunta")
        respuesta = fila.get("respuesta", "")
        if pregunta == PREGUNTA_GUSTA:
            preferencias["gusta"] = respuesta
        elif pregunta == PREGUNTA_EVITAR:
            preferencias["evitar"] = respuesta
        elif pregunta == PREGUNTA_CURSADA:
            for parte in respuesta.split(", "):
                clave, _, valor = parte.partition(": ")
                if clave == "zona":
                    preferencias["zona"] = valor
                elif clave == "turno":
                    preferencias["turno"] = valor
                elif clave == "modalidad":
                    preferencias["modalidad"] = inversa.get(valor, "")
    return preferencias


def _cursada(carrera):
    """Modalidades y turnos de la carrera (de sus ofertas por sede)."""
    modalidades, turnos = [], []
    for oferta in carrera.ofertas.all():
        modalidad = oferta.get_modalidad_display()
        if modalidad not in modalidades:
            modalidades.append(modalidad)
        for turno in (oferta.turnos or "").split(","):
            turno = turno.strip().capitalize()
            if turno and turno not in turnos:
                turnos.append(turno)
    return modalidades, turnos


def resultado_para_mostrar(puntajes, devolucion_json, preferencias):
    """Todo lo que muestra la pantalla de resultado, en datos simples.

    Igual que ``_contexto_resultado`` de la web: las áreas y carreras son
    las de la devolución (no se recalculan) y se omiten las carreras dadas
    de baja.
    """
    from apps.catalogo.models import AreaEstudio, Carrera

    from . import riasec
    from .ia.devolucion import Devolucion

    perfil = riasec.perfil_desde_puntajes(puntajes)
    devolucion = Devolucion.desde_json(devolucion_json) or Devolucion(
        titulo="Tu devolución", resumen=""
    )
    areas_db = AreaEstudio.objects.in_bulk(
        [a["area_id"] for a in devolucion.areas]
    )
    afinidad = {
        afin.area.pk: afin.afinidad for afin in riasec.areas_afines(perfil, 8)
    }
    areas = [
        {"area_id": a["area_id"], "nombre": a["nombre"],
         "por_que": a.get("por_que", ""),
         "codigo": areas_db[a["area_id"]].codigo_riasec,
         "afinidad": afinidad.get(a["area_id"], 0)}
        for a in devolucion.areas if a["area_id"] in areas_db
    ]
    nombres_area = {a["area_id"]: a["nombre"] for a in areas}
    carreras_db = (
        Carrera.objects.select_related("instituto")
        .prefetch_related("ofertas")
        .in_bulk([c["carrera_id"] for c in devolucion.carreras])
    )
    carreras = []
    for item in devolucion.carreras:
        carrera = carreras_db.get(item["carrera_id"])
        if carrera is None or carrera.estado == Carrera.Estado.DADA_DE_BAJA:
            continue
        area_id = item.get("area_id") or carrera.area_id
        modalidades, turnos = _cursada(carrera)
        carreras.append({
            "carrera": carrera,
            "motivo": item.get("motivo", ""),
            "publicada": carrera.estado == Carrera.Estado.PUBLICADA,
            "area_id": area_id,
            "area": nombres_area.get(area_id, ""),
            "modalidades": modalidades,
            "turnos": turnos,
        })
    dimensiones = [
        {"letra": d["letra"], "nombre": d["nombre"],
         "le_gusta": d["le_gusta"], "puntaje": d["puntaje"],
         "destacada": d["letra"] in perfil.codigo}
        for d in perfil.descripcion()
    ]
    return {
        "codigo": perfil.codigo,
        "puntajes": perfil.puntajes,
        "dimensiones": dimensiones,
        "es_ia": devolucion.es_ia,
        "titulo": devolucion.titulo,
        "resumen": devolucion.resumen,
        "fortalezas": devolucion.fortalezas,
        "proximos_pasos": devolucion.proximos_pasos,
        "areas": areas,
        "carreras": carreras,
        "turno": preferencias.get("turno") or "",
        "modalidad": preferencias.get("modalidad") or "",
    }


def contexto_guardado(puntajes, devolucion, preferencias):
    """Rearma el contexto de la IA con las MISMAS áreas y carreras.

    No se recalcula la selección: la IA vuelve a redactar exactamente lo
    que ya se le había mostrado a la persona, en el mismo orden.
    """
    from apps.catalogo.models import AreaEstudio, Carrera

    from . import ia, riasec

    perfil = riasec.perfil_desde_puntajes(puntajes)
    afinidad = {
        a.area.pk: a.afinidad for a in riasec.areas_afines(perfil, 8)
    }
    areas = AreaEstudio.objects.in_bulk(
        [a["area_id"] for a in devolucion.areas]
    )
    afines = [
        riasec.AreaAfin(area=areas[a["area_id"]],
                        afinidad=afinidad.get(a["area_id"], 0))
        for a in devolucion.areas if a["area_id"] in areas
    ]
    por_area = {afin.area.pk: afin for afin in afines}
    carreras = (
        Carrera.objects.select_related("instituto")
        .prefetch_related("ofertas")
        .in_bulk([c["carrera_id"] for c in devolucion.carreras])
    )
    elegidas = []
    for item in devolucion.carreras:
        carrera = carreras.get(item["carrera_id"])
        afin = por_area.get(item.get("area_id"))
        if afin is None and afines:
            afin = afines[0]
        if carrera is None or afin is None:
            continue
        carrera.publicada = carrera.estado == Carrera.Estado.PUBLICADA
        afin.carreras.append(carrera)
        elegidas.append((carrera, afin))
    return ia.Contexto(
        perfil=perfil, afines=afines,
        preferencias=ia.Preferencias.desde(preferencias),
        elegidas=elegidas,
    )


def historial_resumido(usuario, limite=20):
    """Resultados del test con un resumen de áreas (para el perfil)."""
    from .ia.devolucion import Devolucion

    resultados = list(historial(usuario)[:limite])
    for resultado in resultados:
        devolucion = Devolucion.desde_json(resultado.devolucion_ia)
        resultado.con_ia = bool(devolucion and devolucion.es_ia)
        resultado.areas_texto = ", ".join(
            a["nombre"] for a in (devolucion.areas if devolucion else [])
        )
        resultado.codigo = (resultado.puntajes or {}).get("codigo") or (
            _codigo(puntajes_de(resultado))
        )
    return resultados


def _codigo(puntajes):
    from . import riasec

    return riasec.perfil_desde_puntajes(puntajes).codigo
