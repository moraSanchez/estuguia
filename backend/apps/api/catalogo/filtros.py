"""Búsqueda y filtros del catálogo (RF04).

Los parámetros de la URL se validan con un serializer: si llega un valor
inválido (ej. ?modalidad=otra) la API responde 400 explicando el error,
y Swagger documenta cada parámetro.
"""
from rest_framework import serializers

from django.db.models import Q

from apps.catalogo.models import Instituto, OfertaSede, Sede

ORDEN_CARRERAS = {
    "nombre": ["nombre", "id"],
    "-nombre": ["-nombre", "-id"],
    "duracion": ["duracion_anios", "nombre", "id"],
    "-duracion": ["-duracion_anios", "nombre", "id"],
}


def _palabras(texto):
    return [p for p in texto.split() if p][:5]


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
    gestion = serializers.ChoiceField(
        choices=Instituto.Gestion.choices, required=False
    )
    modalidad = serializers.ChoiceField(
        choices=OfertaSede.Modalidad.choices, required=False
    )
    turno = serializers.CharField(
        required=False,
        max_length=30,
        help_text="Ej.: mañana, tarde, noche.",
    )
    localidad = serializers.IntegerField(
        required=False, min_value=1, help_text="ID de la localidad."
    )
    partido = serializers.CharField(
        required=False, max_length=120, help_text="Ej.: CABA, Morón."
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
    if "gestion" in filtros:
        queryset = queryset.filter(instituto__gestion=filtros["gestion"])
    if "duracion_max" in filtros:
        queryset = queryset.filter(duracion_anios__lte=filtros["duracion_max"])

    # Modalidad, turno y zona se evalúan sobre la MISMA oferta: "presencial
    # en Palermo" no incluye una carrera presencial en Morón y a distancia
    # en Palermo.
    oferta = Q()
    if "modalidad" in filtros:
        oferta &= Q(modalidad=filtros["modalidad"])
    if "turno" in filtros:
        oferta &= Q(turnos__icontains=filtros["turno"])
    if "localidad" in filtros:
        oferta &= Q(sede__localidad_id=filtros["localidad"])
    if "partido" in filtros:
        oferta &= Q(sede__localidad__partido__iexact=filtros["partido"])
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
