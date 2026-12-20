"""Lecturas de la app catalogo para el sitio web y el panel."""
from django.core.paginator import Paginator
from django.db.models import Count, Exists, F, OuterRef, Prefetch, Q

from .cache import datos_publicos, listas_formulario
from .models import (
    AreaEstudio,
    Carrera,
    Convenio,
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
    """Lista de áreas con al menos una carrera publicada (en caché)."""
    return datos_publicos("areas_con_publicadas", lambda: list(
        AreaEstudio.objects.annotate(
            cantidad=Count("carreras", filter=Q(carreras__estado=PUBLICADA))
        )
        .filter(cantidad__gt=0)
        .order_by("-cantidad", "nombre")
    ))


def burbujas_inicio():
    """Búsquedas sugeridas del inicio como diccionarios."""
    return [
        {"texto": texto, "etiqueta": etiqueta, "tono": tono}
        for texto, etiqueta, tono in BURBUJAS_INICIO
    ]


def areas_estudio():
    return AreaEstudio.objects.order_by("nombre")


def total_publicadas():
    """Cantidad de carreras publicadas (en caché)."""
    return datos_publicos(
        "total_publicadas",
        lambda: Carrera.objects.filter(estado=PUBLICADA).count(),
    )


def carreras_destacadas(limite=6):
    """Últimas carreras verificadas, para el inicio (lista, en caché)."""
    return datos_publicos(("destacadas", limite), lambda: list(
        Carrera.objects.filter(estado=PUBLICADA)
        .select_related("instituto", "area")
        .order_by("-verificado_en", "nombre")[:limite]
    ))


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


def institutos_con_oferta():
    """Institutos activos del catálogo: con alguna carrera publicada.

    Es el mismo criterio que habilita su ficha pública.
    """
    return Instituto.objects.filter(
        Exists(Carrera.objects.filter(
            instituto=OuterRef("pk"), estado=PUBLICADA
        ))
    ).order_by("nombre")


def carreras_para_consultas():
    """Carreras publicadas que se pueden vincular a una consulta."""
    return (
        Carrera.objects.filter(estado=PUBLICADA)
        .select_related("instituto").order_by("nombre", "instituto__nombre")
    )


def opciones_comunidad():
    """Listas en caché del formulario de la comunidad.

    Solo para mostrar: al publicar se valida contra la base.
    """
    return listas_formulario("opciones_comunidad", lambda: {
        "institutos": list(institutos_para_resenas()),
        "con_oferta": list(institutos_con_oferta().only("id", "nombre")),
        "carreras": list(carreras_para_consultas().only(
            "id", "nombre", "instituto_id", "instituto__nombre"
        )),
    })


def opciones_perfil():
    """Listas en caché del formulario del perfil (zonas y áreas)."""
    return listas_formulario("opciones_perfil", lambda: {
        "localidades": list(localidades()),
        "areas": list(areas()),
    })


def localidades():
    """Todas las zonas, en el orden del modelo (provincia, partido)."""
    return Localidad.objects.all()


def areas():
    """Todas las áreas de estudio, por nombre."""
    return AreaEstudio.objects.all()


# ---------------------------------------------------------------------
# Institutos y convenios para el equipo (app), como en el Django Admin
# ---------------------------------------------------------------------
REGISTROS_POR_PAGINA = 25

# Clave → (etiqueta, campos). El primero es el inicial.
ORDENES_INSTITUTOS = {
    "nombre": ("Nombre (A – Z)", ["nombre", "pk"]),
    "-nombre": ("Nombre (Z – A)", ["-nombre", "pk"]),
    "sin_verificar": (
        "Verificados hace más tiempo",
        [F("verificado_en").asc(nulls_first=True), "nombre", "pk"],
    ),
    "verificados": (
        "Verificados hace menos tiempo",
        [F("verificado_en").desc(nulls_last=True), "nombre", "pk"],
    ),
}
ORDENES_CONVENIOS = {
    "recientes": ("Más recientes", ["-fecha_inicio", "-pk"]),
    "antiguos": ("Más antiguos", ["fecha_inicio", "pk"]),
    "instituto": ("Instituto (A – Z)", ["instituto__nombre", "pk"]),
    "vencen": (
        "Vencimiento del plan",
        [F("suscripcion_vence").asc(nulls_last=True), "pk"],
    ),
}
SI_NO = {"1": True, "0": False}


def _ordenar_y_paginar(registros, ordenes, orden, pagina):
    if orden not in ordenes:
        orden = next(iter(ordenes))
    return {
        "orden": orden,
        "ordenes": [(clave, texto) for clave, (texto, _) in ordenes.items()],
        "pagina": Paginator(
            registros.order_by(*ordenes[orden][1]), REGISTROS_POR_PAGINA
        ).get_page(pagina),
    }


def pagina_institutos(
    *, texto="", gestion="", convenio="", orden="", pagina=None
):
    """Los institutos, con la búsqueda y los filtros del admin.

    Un filtro desconocido no filtra. ``convenio`` es ``"1"`` o ``"0"``.
    """
    institutos = Instituto.objects.annotate(
        cantidad_sedes=Count("sedes")
    )
    if gestion in Instituto.Gestion.values:
        institutos = institutos.filter(gestion=gestion)
    if convenio in SI_NO:
        institutos = institutos.filter(convenio_activo=SI_NO[convenio])
    for palabra in (texto or "").split():
        institutos = institutos.filter(
            Q(nombre__icontains=palabra) | Q(cue__icontains=palabra)
            | Q(pk__in=Sede.objects.filter(
                cueanexo__icontains=palabra
            ).values("instituto_id"))
        )
    return _ordenar_y_paginar(institutos, ORDENES_INSTITUTOS, orden, pagina)


def instituto_para_editar(pk):
    """El instituto con sus sedes, o None. Cada sede trae
    ``cantidad_carreras``: las ofertas que se borran si se la quita."""
    return Instituto.objects.prefetch_related(Prefetch(
        "sedes",
        Sede.objects.select_related("localidad").annotate(
            cantidad_carreras=Count("ofertas")
        ).order_by("direccion", "pk"),
    )).filter(pk=pk).first()


def pagina_convenios(
    *, texto="", tipo="", estado="", plan="", suscripcion="",
    cancela="", orden="", pagina=None
):
    """Los convenios, con la búsqueda y los filtros del admin."""
    convenios = Convenio.objects.select_related("instituto")
    for campo, valor, opciones in (
        ("tipo", tipo, Convenio.Tipo),
        ("estado", estado, Convenio.Estado),
        ("plan", plan, Convenio.Plan),
        ("estado_suscripcion", suscripcion, Convenio.EstadoSuscripcion),
    ):
        if valor in opciones.values:
            convenios = convenios.filter(**{campo: valor})
    if cancela in SI_NO:
        convenios = convenios.filter(cancelar_al_vencer=SI_NO[cancela])
    for palabra in (texto or "").split():
        convenios = convenios.filter(
            Q(instituto__nombre__icontains=palabra)
            | Q(email_contacto__icontains=palabra)
        )
    return _ordenar_y_paginar(convenios, ORDENES_CONVENIOS, orden, pagina)


def convenio_para_editar(pk):
    return (
        Convenio.objects.select_related("instituto").filter(pk=pk).first()
    )


def pagos_de_convenio(convenio):
    """(cantidad, aprobados) de los pagos con Mercado Pago."""
    pagos = list(convenio.pagos.all())
    return len(pagos), sum(
        pago.estado == pago.Estado.APPROVED for pago in pagos
    )
