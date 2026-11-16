"""Puntaje RIASEC con reglas fijas y cruce con el catálogo (RF07, RF08).

A iguales respuestas, igual resultado: la IA nunca interviene en el
puntaje (decisión C3). Cada dimensión se normaliza de 0 a 100 según
cuántas preguntas tuvo, así que el resultado no depende de la cantidad de
preguntas del cuestionario.
"""
from dataclasses import dataclass, field

from django.db.models import Q

from apps.catalogo.models import AreaEstudio, Carrera

ORDEN = ("R", "I", "A", "S", "E", "C")

DIMENSIONES = {
    "R": {
        "nombre": "Realista",
        "le_gusta": "actividades prácticas, con herramientas, máquinas o al "
                    "aire libre",
        "fortalezas": ["resolver problemas concretos con las manos",
                       "aprender haciendo",
                       "trabajar con herramientas y tecnología"],
    },
    "I": {
        "nombre": "Investigador",
        "le_gusta": "analizar, investigar y entender cómo funcionan las cosas",
        "fortalezas": ["pensamiento analítico", "curiosidad por aprender",
                       "resolver problemas complejos"],
    },
    "A": {
        "nombre": "Artístico",
        "le_gusta": "crear, diseñar y expresarte con tu propio estilo",
        "fortalezas": ["creatividad", "sensibilidad estética",
                       "comunicar ideas de forma original"],
    },
    "S": {
        "nombre": "Social",
        "le_gusta": "enseñar, cuidar y ayudar a otras personas",
        "fortalezas": ["empatía", "comunicación con las personas",
                       "trabajo en equipo"],
    },
    "E": {
        "nombre": "Emprendedor",
        "le_gusta": "liderar, organizar proyectos y convencer",
        "fortalezas": ["iniciativa", "liderazgo",
                       "capacidad para tomar decisiones"],
    },
    "C": {
        "nombre": "Convencional",
        "le_gusta": "ordenar, planificar y seguir procedimientos",
        "fortalezas": ["organización", "atención al detalle",
                       "constancia y prolijidad"],
    },
}

# Palabras del nombre de la carrera que la vinculan con un área cuando
# todavía no tiene el área asignada (el catálogo de la ingesta llega sin
# área: decisión 03). Se buscan sin distinguir mayúsculas.
PALABRAS_POR_AREA = {
    "Tecnología e Informática": [
        "sistemas", "informát", "programación", "software", "redes",
        "datos", "ciberseguridad", "desarrollo de", "computación",
        "telecomunicaciones", "inteligencia artificial", "videojuegos",
    ],
    "Salud y Bienestar": [
        "enfermer", "salud", "laboratorio clínico", "análisis clínicos",
        "radiolog", "instrumentación",
        "kinesiolog", "farmac", "odontolog", "nutrici", "hemoterapia",
        "acompañamiento terapéutico", "emergencias", "cosmetolog",
        "hospitalari", "estética", "podolog", "masoterapia",
    ],
    "Administración y Negocios": [
        "administración", "contab", "marketing", "comercio", "recursos "
        "humanos", "gestión", "finanzas", "seguros", "comercial", "aduaner",
        "logística", "despacho", "negocios", "emprendimientos", "bancari",
        "secretariado", "coaching",
    ],
    "Educación y Profesorados": [
        "profesorado", "docen", "educación", "maestr", "pedagog",
        "psicopedagog", "nivel inicial",
    ],
    "Diseño y Arte": [
        "diseño", "artes", "arte ", "música", "músic", "teatro", "fotograf",
        "multimedia", "cine", "animación", "danza", "ilustración",
        "audiovisual", "actuación", "producción musical", "moda",
        "indumentaria", "interiores",
    ],
    "Turismo y Gastronomía": [
        "turismo", "gastronom", "hoteler", "cocina", "chef", "pastel",
        "eventos", "sommel", "viajes", "panader", "bartender",
    ],
    "Ciencias Sociales y Jurídicas": [
        "periodismo", "comunicación social", "trabajo social", "jurídic",
        "bibliotec", "traduct", "idioma", "inglés", "relaciones públicas",
        "ceremonial", "psicología social", "minoridad", "derecho",
        "locución", "historia",
    ],
    "Industria y Técnica": [
        "mecánic", "electrónic", "electricidad", "eléctric", "automotor",
        "industrial", "construcción", "energía", "seguridad e higiene",
        "química", "agro", "mantenimiento", "mecatrónica", "automatización",
        "higiene", "petróleo", "aeronáut", "refrigeración", "obras",
    ],
}


@dataclass
class Perfil:
    """Resultado RIASEC calculado con reglas fijas."""

    puntajes: dict  # {"R": 0-100, ...}
    sumas: dict  # {"R": suma cruda, ...}
    ranking: list  # ["S", "A", ...] de mayor a menor (empates: R-I-A-S-E-C)
    codigo: str  # 2 o 3 letras predominantes

    @property
    def principales(self):
        return list(self.codigo)

    def descripcion(self):
        return [
            {"letra": d, **DIMENSIONES[d], "puntaje": self.puntajes[d]}
            for d in self.ranking
        ]


def calcular_perfil(preguntas, valores):
    """Calcula el perfil a partir de las respuestas.

    ``preguntas``: lista de dimensiones ("R", "I"...) en el orden del
    cuestionario. ``valores``: lista de enteros de 1 a 5, mismo orden.
    """
    if len(preguntas) != len(valores):
        raise ValueError("Faltan respuestas.")
    sumas = {d: 0 for d in ORDEN}
    cantidades = {d: 0 for d in ORDEN}
    for dimension, valor in zip(preguntas, valores):
        if dimension not in sumas:
            raise ValueError(f"Dimensión desconocida: {dimension}")
        if not 1 <= int(valor) <= 5:
            raise ValueError("Cada respuesta va de 1 a 5.")
        sumas[dimension] += int(valor)
        cantidades[dimension] += 1

    puntajes = {}
    for d in ORDEN:
        n = cantidades[d]
        puntajes[d] = (
            round((sumas[d] - n) / (4 * n) * 100) if n else 0
        )
    return perfil_desde_puntajes(puntajes, sumas)


def perfil_desde_puntajes(puntajes, sumas=None):
    """Ranking y código a partir de los porcentajes ya calculados."""
    puntajes = {d: int(puntajes.get(d, 0)) for d in ORDEN}
    ranking = sorted(ORDEN, key=lambda d: (-puntajes[d], ORDEN.index(d)))
    # Código de 3 letras, salvo que la tercera quede muy lejos de la segunda
    # (no aporta al perfil).
    tercera_cerca = puntajes[ranking[1]] - puntajes[ranking[2]] <= 15
    codigo = "".join(ranking[:3] if tercera_cerca else ranking[:2])
    return Perfil(puntajes=puntajes, sumas=sumas or {}, ranking=ranking,
                  codigo=codigo)


@dataclass
class AreaAfin:
    area: AreaEstudio
    afinidad: int  # 0-100
    carreras: list = field(default_factory=list)


def areas_afines(perfil, limite=3):
    """Áreas ordenadas por afinidad con el perfil.

    Afinidad = promedio ponderado de las letras del código del área: la
    primera letra pesa el doble (es la dimensión principal del área).
    """
    resultado = []
    for area in AreaEstudio.objects.all():
        letras = [x for x in area.codigo_riasec if x in perfil.puntajes]
        if not letras:
            continue
        pesos = [2] + [1] * (len(letras) - 1)
        afinidad = round(
            sum(perfil.puntajes[x] * p for x, p in zip(letras, pesos))
            / sum(pesos)
        )
        resultado.append(AreaAfin(area=area, afinidad=afinidad))
    resultado.sort(key=lambda a: (-a.afinidad, a.area.nombre))
    return resultado[:limite]


def _filtro_area(area):
    """Carreras del área, o sin área cuyo nombre coincide con sus palabras."""
    filtro = Q(area=area)
    palabras = Q()
    for palabra in PALABRAS_POR_AREA.get(area.nombre, []):
        palabras |= Q(nombre__icontains=palabra)
    if palabras:
        filtro |= Q(area__isnull=True) & palabras
    return filtro


def _ofertas(carrera):
    return list(carrera.ofertas.all())


def coincide_turno(carrera, turno):
    if not turno:
        return False
    return any(turno.lower() in (o.turnos or "").lower()
               for o in _ofertas(carrera))


def coincide_modalidad(carrera, modalidad):
    if not modalidad:
        return False
    return any(o.modalidad == modalidad for o in _ofertas(carrera))


AREA_EDUCACION = "Educación y Profesorados"


def _clave_orden(carrera, area, turno, modalidad):
    """Orden fijo dentro de un área (siempre el mismo para iguales datos).

    1. publicadas antes que en revisión, 2. fuera del área de Educación,
    los profesorados van después (forman docentes de esa disciplina),
    3. coincide el turno, 4. coincide la modalidad, 5. nombre, 6. id.
    """
    profesorado_ajeno = (
        area.nombre != AREA_EDUCACION
        and "profesorado" in carrera.nombre.lower()
    )
    return (
        0 if carrera.publicada else 1,
        1 if profesorado_ajeno else 0,
        0 if coincide_turno(carrera, turno) else 1,
        0 if coincide_modalidad(carrera, modalidad) else 1,
        carrera.nombre.lower(),
        carrera.pk,
    )


def carreras_para_area(area, turno="", modalidad="", limite=6):
    """Carreras reales del catálogo vinculadas con el área, ya ordenadas.

    Incluye publicadas y, como referencia, borradores (``publicada`` =
    False). Nunca carreras dadas de baja.
    """
    candidatas = list(
        Carrera.objects.filter(
            estado__in=[Carrera.Estado.PUBLICADA, Carrera.Estado.BORRADOR]
        )
        .filter(_filtro_area(area))
        .select_related("instituto")
        .prefetch_related("ofertas")
        .order_by("nombre", "pk")
    )
    for carrera in candidatas:
        carrera.publicada = carrera.estado == Carrera.Estado.PUBLICADA
    candidatas.sort(key=lambda c: _clave_orden(c, area, turno, modalidad))
    return candidatas[:limite]


# Cuántas carreras se eligen de cada área afín (en orden de afinidad).
REPARTO_POR_AREA = (2, 2, 1)


def recomendar(perfil, turno="", modalidad="", limite_areas=3,
               carreras_por_area=6):
    """Áreas afines con sus carreras candidatas (sin repetir carreras)."""
    vistas = set()
    afines = areas_afines(perfil, limite=limite_areas)
    for afin in afines:
        carreras = []
        for carrera in carreras_para_area(afin.area, turno, modalidad,
                                          carreras_por_area):
            if carrera.pk not in vistas:
                vistas.add(carrera.pk)
                carreras.append(carrera)
        afin.carreras = carreras
    return afines


def elegir_carreras(afines, total=5):
    """Lista cerrada y ordenada de carreras para recomendar.

    Determinista: se toman 2 del área más afín, 2 de la segunda y 1 de la
    tercera (si un área no alcanza, se completa con las siguientes de las
    áreas en el mismo orden). Devuelve ``[(carrera, area_afin), ...]``.
    """
    elegidas = []
    nombres = set()  # no repetir la misma carrera de dos institutos

    def agregar(carrera, afin):
        clave = carrera.nombre.strip().lower()
        if clave in nombres:
            return False
        nombres.add(clave)
        elegidas.append((carrera, afin))
        return True

    for afin, cupo in zip(afines, REPARTO_POR_AREA):
        tomadas = 0
        for carrera in afin.carreras:
            if tomadas >= cupo:
                break
            tomadas += agregar(carrera, afin)
    for afin in afines:  # completar si faltan
        for carrera in afin.carreras:
            if len(elegidas) >= total:
                break
            agregar(carrera, afin)
    # Mantener el orden por área (afinidad) y, dentro, el orden fijo.
    posicion = {id(a): i for i, a in enumerate(afines)}
    elegidas.sort(key=lambda par: (
        posicion[id(par[1])], par[1].carreras.index(par[0])
    ))
    return elegidas[:total]
