"""Búsqueda y filtros del catálogo (RF04).

Los parámetros de la URL se validan con un serializer: si llega un valor
inválido (ej. ?modalidad=otra) la API responde 400 explicando el error,
y Swagger documenta cada parámetro.
"""
from rest_framework import serializers

from django.db.models import Q

from apps.catalogo.models import Instituto, OfertaSede, Sede

# Opciones del buscador, iguales a las de la web (``apps/web/views.py``):
# la app Android las pide a ``GET catalogo/filtros/``.
OPCIONES_ZONA = [
    ("CABA", "CABA"),
    ("Buenos Aires", "GBA / Prov. Buenos Aires"),
]
# El padrón oficial guarda CABA con su nombre completo: la zona "CABA"
# busca las dos formas.
PROVINCIAS_POR_ZONA = {
    "CABA": ["CABA", "Ciudad Autónoma de Buenos Aires"],
    "Buenos Aires": ["Buenos Aires"],
}
OPCIONES_TURNO = [("mañana", "Mañana"), ("tarde", "Tarde"), ("noche", "Noche")]
OPCIONES_ORDEN = [
    ("nombre", "Carrera (A – Z)"),
    ("-nombre", "Carrera (Z – A)"),
    ("instituto", "Instituto (A – Z)"),
    ("-instituto", "Instituto (Z – A)"),
    ("duracion", "Duración (más corta)"),
    ("-duracion", "Duración (más larga)"),
]

ORDEN_CARRERAS = {
    "nombre": ["nombre", "id"],
    "-nombre": ["-nombre", "-id"],
    "instituto": ["instituto__nombre", "nombre", "id"],
    "-instituto": ["-instituto__nombre", "nombre", "id"],
    "duracion": ["duracion_anios", "nombre", "id"],
    "-duracion": ["-duracion_anios", "nombre", "id"],
}


# Rangos de duración del buscador web (en años).
RANGOS_DURACION = {
    "hasta_2": ("Hasta 2 años", None, 2),
    "2_a_3": ("Más de 2 y hasta 3 años", 2, 3),
    "mas_de_3": ("Más de 3 años", 3, None),
}


def grupos_de_filtros():
    """Grupos de casillas del buscador: (parámetro, título, opciones)."""
    return [
        ("provincia", "Zona", OPCIONES_ZONA),
        ("modalidad", "Modalidad", OfertaSede.Modalidad.choices),
        (
            "duracion",
            "Duración de la carrera",
            [(clave, datos[0]) for clave, datos in RANGOS_DURACION.items()],
        ),
        ("turno", "Turno", OPCIONES_TURNO),
        ("gestion", "Tipo de gestión", Instituto.Gestion.choices),
    ]


def _provincias(elegidas):
    """Expande cada zona del buscador a las provincias del padrón."""
    provincias = []
    for zona in elegidas:
        for provincia in PROVINCIAS_POR_ZONA.get(zona, [zona]):
            if provincia not in provincias:
                provincias.append(provincia)
    return provincias


def _palabras(texto):
    return [p for p in texto.split() if p][:5]


def _lista(child, ayuda):
    """Filtro que acepta varios valores: ?modalidad=a&modalidad=b."""
    return serializers.ListField(
        child=child, required=False, allow_empty=True, help_text=ayuda
    )


class CarreraFiltroSerializer(serializers.Serializer):
    q = serializers.CharField(
        required=False,
        max_length=100,
        help_text=(
            "Texto libre: busca en carrera, título, instituto, área y "
            "localidad de las sedes. Cada palabra debe coincidir."
        ),
    )
    area = serializers.IntegerField(
        required=False, min_value=1, help_text="ID del área de estudio."
    )
    instituto = serializers.IntegerField(
        required=False, min_value=1, help_text="ID del instituto."
    )
    gestion = _lista(
        serializers.ChoiceField(choices=Instituto.Gestion.choices),
        "Uno o más tipos de gestión.",
    )
    modalidad = _lista(
        serializers.ChoiceField(choices=OfertaSede.Modalidad.choices),
        "Una o más modalidades.",
    )
    turno = _lista(
        serializers.CharField(max_length=30),
        "Uno o más turnos. Ej.: mañana, tarde, noche.",
    )
    localidad = serializers.IntegerField(
        required=False, min_value=1, help_text="ID de la localidad."
    )
    partido = serializers.CharField(
        required=False, max_length=120, help_text="Ej.: CABA, Morón."
    )
    provincia = _lista(
        serializers.CharField(max_length=120),
        "Una o más provincias. Ej.: CABA, Buenos Aires.",
    )
    duracion = _lista(
        serializers.ChoiceField(choices=list(RANGOS_DURACION)),
        "Uno o más rangos de duración: hasta_2, 2_a_3, mas_de_3.",
    )
    duracion_max = serializers.DecimalField(
        required=False,
        max_digits=3,
        decimal_places=1,
        min_value=0,
        help_text="Duración máxima en años.",
    )
    orden = serializers.ChoiceField(
        choices=list(ORDEN_CARRERAS), default="nombre", required=False
    )


def filtrar_carreras(queryset, filtros):
    for palabra in _palabras(filtros.get("q", "")):
        en_sedes = OfertaSede.objects.filter(
            Q(sede__localidad__nombre__icontains=palabra)
            | Q(sede__localidad__partido__icontains=palabra)
        ).values("carrera_id")
        queryset = queryset.filter(
            Q(nombre__icontains=palabra)
            | Q(titulo__icontains=palabra)
            | Q(instituto__nombre__icontains=palabra)
            | Q(area__nombre__icontains=palabra)
            | Q(id__in=en_sedes)
        )

    if "area" in filtros:
        queryset = queryset.filter(area_id=filtros["area"])
    if "instituto" in filtros:
        queryset = queryset.filter(instituto_id=filtros["instituto"])
    if filtros.get("gestion"):
        queryset = queryset.filter(instituto__gestion__in=filtros["gestion"])
    if "duracion_max" in filtros:
        queryset = queryset.filter(duracion_anios__lte=filtros["duracion_max"])
    if filtros.get("duracion"):
        rangos = Q()
        for clave in filtros["duracion"]:
            _, desde, hasta = RANGOS_DURACION[clave]
            rango = Q()
            if desde is not None:
                rango &= Q(duracion_anios__gt=desde)
            if hasta is not None:
                rango &= Q(duracion_anios__lte=hasta)
            rangos |= rango
        queryset = queryset.filter(rangos)

    # Modalidad, turno y zona se evalúan sobre la MISMA oferta: "presencial
    # en Palermo" no incluye una carrera presencial en Morón y a distancia
    # en Palermo.
    # Dentro de un mismo filtro los valores se combinan con "o".
    oferta = Q()
    if filtros.get("modalidad"):
        oferta &= Q(modalidad__in=filtros["modalidad"])
    if filtros.get("turno"):
        turnos = Q()
        for turno in filtros["turno"]:
            turnos |= Q(turnos__icontains=turno)
        oferta &= turnos
    if "localidad" in filtros:
        oferta &= Q(sede__localidad_id=filtros["localidad"])
    if "partido" in filtros:
        oferta &= Q(sede__localidad__partido__iexact=filtros["partido"])
    if filtros.get("provincia"):
        provincias = Q()
        for provincia in _provincias(filtros["provincia"]):
            provincias |= Q(sede__localidad__provincia__iexact=provincia)
        oferta &= provincias
    if oferta:
        queryset = queryset.filter(
            id__in=OfertaSede.objects.filter(oferta).values("carrera_id")
        )

    return queryset.order_by(*ORDEN_CARRERAS[filtros.get("orden", "nombre")])


class InstitutoFiltroSerializer(serializers.Serializer):
    q = serializers.CharField(
        required=False, max_length=100, help_text="Nombre del instituto."
    )
    gestion = serializers.ChoiceField(
        choices=Instituto.Gestion.choices, required=False
    )
    localidad = serializers.IntegerField(
        required=False, min_value=1, help_text="ID de la localidad."
    )
    partido = serializers.CharField(required=False, max_length=120)


def filtrar_institutos(queryset, filtros):
    for palabra in _palabras(filtros.get("q", "")):
        queryset = queryset.filter(nombre__icontains=palabra)
    if "gestion" in filtros:
        queryset = queryset.filter(gestion=filtros["gestion"])

    sede = Q()
    if "localidad" in filtros:
        sede &= Q(localidad_id=filtros["localidad"])
    if "partido" in filtros:
        sede &= Q(localidad__partido__iexact=filtros["partido"])
    if sede:
        queryset = queryset.filter(
            id__in=Sede.objects.filter(sede).values("instituto_id")
        )
    return queryset
