"""Lecturas de la app catalogo para el sitio web y el panel."""
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q

from .models import (
    AreaEstudio,
    Carrera,
    Instituto,
    Localidad,
    OfertaSede,
    Sede,
)

PUBLICADA = Carrera.Estado.PUBLICADA
BORRADOR = Carrera.Estado.BORRADOR

# Búsquedas sugeridas del inicio ("burbujas" del hero): texto que se
# busca, etiqueta que se muestra y tono del "#". Son las mismas que
# ``BURBUJAS`` de ``apps/web/views.py``; la API (app Android) las lee de
# acá.
BURBUJAS_INICIO = [
    ("Análisis de Sistemas", "AnálisisDeSistemas", "brand"),
    ("Enfermería", "Enfermería", "emerald"),
    ("Diseño", "DiseñoGráfico", "indigo"),
    ("Profesorado", "Profesorados", "amber"),
    ("Administración", "Administración", "brand"),
    ("Gastronomía", "Gastronomía", "rose"),
]

# Carrera a la que le falta algún dato obligatorio para publicarse
# (decisión 03).
INCOMPLETA = (
    Q(area__isnull=True) | Q(duracion_anios__isnull=True) | Q(titulo="")
)

ESTADOS_PANEL = ("borrador", "publicada")

# Orden del listado del panel (el id desempata nombres repetidos).
ORDEN_PANEL = {
    "recientes": ["-pk"],
    "nombre": ["nombre", "instituto__nombre", "pk"],
    "-nombre": ["-nombre", "instituto__nombre", "pk"],
    "instituto": ["instituto__nombre", "nombre", "pk"],
    "-instituto": ["-instituto__nombre", "nombre", "pk"],
}
ORDEN_PANEL_INICIAL = "recientes"
OPCIONES_ORDEN_PANEL = [
    ("recientes", "Más recientes"),
    ("nombre", "Carrera (A – Z)"),
    ("-nombre", "Carrera (Z – A)"),
    ("instituto", "Instituto (A – Z)"),
    ("-instituto", "Instituto (Z – A)"),
]
REVISION_POR_PAGINA = 25


def areas_con_publicadas():
    """Áreas de estudio que tienen al menos una carrera publicada."""
    return (
        AreaEstudio.objects.annotate(
            cantidad=Count("carreras", filter=Q(carreras__estado=PUBLICADA))
        )
        .filter(cantidad__gt=0)
        .order_by("-cantidad", "nombre")
    )


def burbujas_inicio():
    """Búsquedas sugeridas del inicio como diccionarios."""
    return [
        {"texto": texto, "etiqueta": etiqueta, "tono": tono}
        for texto, etiqueta, tono in BURBUJAS_INICIO
    ]


def areas_estudio():
    return AreaEstudio.objects.order_by("nombre")


def total_publicadas():
    return Carrera.objects.filter(estado=PUBLICADA).count()


def carreras_destacadas(limite=6):
    """Últimas carreras verificadas, para el explorador del inicio."""
    return (
        Carrera.objects.filter(estado=PUBLICADA)
        .select_related("instituto", "area")
        .order_by("-verificado_en", "nombre")[:limite]
    )


def carreras_por_area(ids_area, limite_por_area=4):
    """Carreras publicadas de cada área, para el resultado del test.

    Devuelve ``{area_id: [carrera, ...]}``.
    """
    resultado = {area_id: [] for area_id in ids_area}
    carreras = (
        Carrera.objects.filter(estado=PUBLICADA, area_id__in=ids_area)
        .select_related("instituto")
        .order_by("nombre")
    )
    for carrera in carreras:
        lista = resultado[carrera.area_id]
        if len(lista) < limite_por_area:
            lista.append(carrera)
    return resultado


def resumen_catalogo():
    """Contadores para las tarjetas del panel."""
    return Carrera.objects.aggregate(
        borradores=Count("pk", filter=Q(estado=BORRADOR)),
        publicadas=Count("pk", filter=Q(estado=PUBLICADA)),
        incompletas=Count("pk", filter=Q(estado=BORRADOR) & INCOMPLETA),
    )


def carreras_para_revisar(
    *, estado="", texto="", solo_incompletas=False, orden="recientes"
):
    """Carreras del panel de revisión (por defecto, las más recientes)."""
    queryset = Carrera.objects.exclude(estado=Carrera.Estado.DADA_DE_BAJA)
    if estado in ESTADOS_PANEL:
        queryset = queryset.filter(estado=estado)
    if solo_incompletas:
        queryset = queryset.filter(INCOMPLETA)
    for palabra in (texto or "").split()[:5]:
        queryset = queryset.filter(
            Q(nombre__icontains=palabra)
            | Q(instituto__nombre__icontains=palabra)
        )
    return queryset.select_related("instituto", "area", "fuente").order_by(
        *ORDEN_PANEL.get(orden, ORDEN_PANEL["recientes"])
    )


def accion_de_revision(carrera):
    """El botón de una carrera en el panel (``web/panel.html``).

    Solo las que dan ``publicar`` se pueden seleccionar.
    """
    if carrera.estado == PUBLICADA:
        return "revisar"
    if carrera.campos_faltantes_para_publicar():
        return "completar"
    return "publicar"


def pagina_revision(
    *, estado="", texto="", solo_incompletas=False, orden="", pagina=1
):
    """Todo lo que muestra la revisión del catálogo (web y app).

    Un orden desconocido usa el inicial y una página que no existe, la más
    cercana.
    """
    if orden not in ORDEN_PANEL:
        orden = ORDEN_PANEL_INICIAL
    resumen = resumen_catalogo()
    return {
        "resumen": resumen,
        "listas_para_publicar": (
            resumen["borradores"] - resumen["incompletas"]
        ),
        "estado": estado,
        "estados": [
            ("", "Todas", resumen["borradores"] + resumen["publicadas"]),
            ("borrador", "Borrador", resumen["borradores"]),
            ("publicada", "Publicada", resumen["publicadas"]),
        ],
        "texto": texto,
        "solo_incompletas": solo_incompletas,
        "orden": orden,
        "pagina": Paginator(
            carreras_para_revisar(
                estado=estado, texto=texto,
                solo_incompletas=solo_incompletas, orden=orden,
            ),
            REVISION_POR_PAGINA,
        ).get_page(pagina),
    }


def carrera_para_editar(pk):
    """La carrera del editor del panel, en cualquier estado, o None."""
    return (
        Carrera.objects.select_related("instituto", "area", "fuente")
        .prefetch_related(
            Prefetch("ofertas", OfertaSede.objects.order_by("pk")),
            "periodos_inscripcion",
        )
        .filter(pk=pk).first()
    )


def sedes_de_instituto(instituto_id):
    """Las sedes que se pueden elegir para una carrera del instituto."""
    return Sede.objects.filter(
        instituto_id=instituto_id
    ).select_related("localidad").order_by("direccion")


def etiqueta_sede(sede):
    return f"{sede.direccion} ({sede.localidad})"


def institutos_para_resenas():
    """Institutos que se pueden reseñar en la comunidad."""
    return Instituto.objects.only("id", "nombre").order_by("nombre")


def localidades():
    """Todas las zonas, en el orden del modelo (provincia, partido)."""
    return Localidad.objects.all()


def areas():
    """Todas las áreas de estudio, por nombre."""
    return AreaEstudio.objects.all()
