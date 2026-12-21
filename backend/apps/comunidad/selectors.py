"""Lecturas de la app comunidad."""
import logging
import unicodedata

from django.core.paginator import Paginator
from django.db import DatabaseError, connection
from django.db.models import (
    Count,
    Exists,
    Func,
    OuterRef,
    Prefetch,
    Q,
    TextField,
    Value,
)
from django.db.models.functions import Lower

from apps.cuentas.models import AvatarUsuario

from .models import (
    AdjuntoPublicacion,
    Denuncia,
    DenunciaRespuesta,
    NotificacionComunidad,
    Publicacion,
    PublicacionGuardada,
    Respuesta,
    Voto,
)

logger = logging.getLogger(__name__)

# Filtros de la pestaña Comunidad: (valor, etiqueta). "resenas" filtra por
# tipo; el resto, por categoría de consulta.
FILTRO_RESENAS = "resenas"
CATEGORIAS = [
    ("", "Todas"),
    (Publicacion.Categoria.CURSADA, "Cursada"),
    (Publicacion.Categoria.SALIDA_LABORAL, "Salida laboral"),
    (Publicacion.Categoria.INSCRIPCION, "Inscripción"),
    (FILTRO_RESENAS, "Reseñas"),
    (Publicacion.Categoria.PROFESORADOS, "Profesorados"),
]
# El pk desempata lo creado en el mismo instante.
ORDENES = {
    "recientes": ("-creada_en", "-pk"),
    "votadas": ("-cantidad_votos", "-creada_en", "-pk"),
}
ETIQUETAS_ORDEN = [("recientes", "Recientes"), ("votadas", "Más votadas")]
# Atajos de búsqueda de "Temas populares" (los mismos que la web).
TEMAS_POPULARES = [
    "Enfermería", "Trabajar y estudiar", "Profesorados", "Programación",
    "Inscripción 2027",
]
POR_PAGINA = 10
# Alcanza para el nombre completo de cualquier instituto del catálogo.
MAXIMO_PALABRAS = 15
CAMPOS_BUSCADOS = {
    "_titulo": "titulo",
    "_texto": "texto",
    "_instituto": "instituto__nombre",
    "_carrera": "carrera__nombre",
}


def sin_tildes(texto):
    """En minúsculas y sin tildes, para comparar lo que se escribe."""
    descompuesto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _columna_sin_tildes(campo):
    """``sin_tildes`` en la base, sin depender de la extensión unaccent."""
    return Func(
        Lower(campo), Value("áéíóúüñàèìòùâêîôûäëïöãõç"),
        Value("aeiouunaeiouaeiouaeioaoc"),
        function="translate", output_field=TextField(),
    )


def _buscar(queryset, texto):
    """Publicaciones que contienen todas las palabras de ``texto``.

    Mira título, detalle, instituto, carrera y categoría, sin importar
    tildes ni mayúsculas. El nombre completo de un instituto trae solo lo
    suyo: «… N° 11» no incluye «… N° 110».
    """
    buscado = " ".join(sin_tildes(texto).split())
    if not buscado:
        return queryset
    queryset = queryset.alias(**{
        alias: _columna_sin_tildes(campo)
        for alias, campo in CAMPOS_BUSCADOS.items()
    })
    if queryset.filter(_instituto=buscado).exists():
        return queryset.filter(
            Q(_instituto=buscado) | Q(_titulo__contains=buscado)
            | Q(_texto__contains=buscado)
        )
    for palabra in list(dict.fromkeys(buscado.split()))[:MAXIMO_PALABRAS]:
        condicion = Q()
        for alias in CAMPOS_BUSCADOS:
            condicion |= Q(**{f"{alias}__contains": palabra})
        if len(palabra) > 3:
            condicion |= Q(categoria__in=[
                valor for valor, etiqueta in Publicacion.Categoria.choices
                if palabra in sin_tildes(etiqueta)
            ])
        queryset = queryset.filter(condicion)
    return queryset


def _visibles_para(usuario):
    """Publicadas para todos; las propias en moderación, para su autor."""
    filtro = Q(estado=Publicacion.Estado.PUBLICADA)
    if usuario is not None and usuario.is_authenticated:
        filtro |= Q(autor=usuario, estado=Publicacion.Estado.PENDIENTE)
    return filtro


def _hizo(modelo, usuario, campo="publicacion"):
    """Si ``usuario`` tiene un ``modelo`` (voto, denuncia…) de la fila."""
    return Exists(modelo.objects.filter(
        **{campo: OuterRef("pk")}, usuario=usuario
    ))


def publicaciones(usuario=None, *, categoria="", texto="",
                  orden="recientes", solo_guardadas=False, publicacion=None):
    """Publicaciones de la pestaña Comunidad, con votos y respuestas.

    Con sesión trae también lo que hizo ``usuario`` (ver ``marcas``).
    ``solo_guardadas``: las que guardó ``usuario`` y siguen a la vista.
    ``publicacion``: solo esa (al abrir una notificación).
    """
    queryset = Publicacion.objects.filter(_visibles_para(usuario))
    if publicacion is not None:
        queryset = queryset.filter(pk=publicacion)
    if solo_guardadas:
        queryset = queryset.filter(guardados__usuario=usuario)
    if categoria == FILTRO_RESENAS:
        queryset = queryset.filter(tipo=Publicacion.Tipo.RESENA)
    elif categoria:
        queryset = queryset.filter(categoria=categoria)
    queryset = _buscar(queryset, texto)
    respuestas = Respuesta.objects.filter(estado=Respuesta.Estado.PUBLICADA)
    if usuario is not None and usuario.is_authenticated:
        queryset = queryset.annotate(
            votada=_hizo(Voto, usuario),
            guardada=_hizo(PublicacionGuardada, usuario),
            denunciada=_hizo(Denuncia, usuario),
        )
        respuestas = Respuesta.objects.filter(
            Q(estado=Respuesta.Estado.PUBLICADA)
            | Q(autor=usuario, estado=Respuesta.Estado.PENDIENTE)
        ).annotate(
            denunciada=_hizo(DenunciaRespuesta, usuario, "respuesta")
        )
    return (
        queryset.select_related("autor", "instituto", "carrera", "adjunto")
        .defer("adjunto__contenido")
        .annotate(cantidad_votos=Count("votos", distinct=True))
        .prefetch_related(
            Prefetch(
                "respuestas",
                queryset=respuestas.select_related("autor").order_by(
                    "creada_en", "pk"
                ),
                to_attr="respuestas_visibles",
            )
        )
        .order_by(*ORDENES.get(orden, ORDENES["recientes"]))
    )


def marcas(publicaciones):
    """Lo que votó, guardó o denunció quien pidió ``publicaciones``.

    Conjuntos de ids, leídos de lo que ya anotó la consulta (vacíos sin
    sesión).
    """
    respuestas = [r for p in publicaciones for r in p.respuestas_visibles]

    def con(objetos, marca):
        return {o.pk for o in objetos if getattr(o, marca, False)}

    return {
        "votadas": con(publicaciones, "votada"),
        "guardadas": con(publicaciones, "guardada"),
        "denunciadas": con(publicaciones, "denunciada"),
        "respuestas_denunciadas": con(respuestas, "denunciada"),
    }


def notificaciones(usuario):
    """Notificaciones de ``usuario``, la más nueva primero.

    Solo las de respuestas que siguen a la vista: si el equipo oculta la
    respuesta o la publicación, el aviso desaparece (y no cuenta).
    """
    if usuario is None or not usuario.is_authenticated:
        return NotificacionComunidad.objects.none()
    return (
        NotificacionComunidad.objects.visibles()
        .filter(destinatario=usuario)
        .select_related("actor", "publicacion", "respuesta")
    )


def notificaciones_sin_leer(usuario):
    """Cantidad para el punto rojo de «Comunidad» (como «Mis consultas»).

    Si la consulta falla (ej. falta la migración), devuelve 0 y lo deja en
    el log: un punto rojo nunca tira la página ni el perfil de la app.
    Dentro de una transacción el error sube, porque la deja inutilizable.
    """
    sin_leer = notificaciones(usuario).filter(leida=False)
    if connection.in_atomic_block:
        return sin_leer.count()
    try:
        return sin_leer.count()
    except DatabaseError:
        logger.exception("No se pudieron contar las notificaciones.")
        return 0


def respuesta_propia(usuario, pk):
    """Respuesta que ``usuario`` escribió y puede editar o eliminar."""
    return Respuesta.objects.filter(
        pk=pk, autor=usuario, estado__in=Respuesta.ESTADOS_GESTIONABLES
    ).first()


def respuesta_para_denunciar(usuario, pk):
    """Respuesta a la vista de todos y escrita por otra persona."""
    return Respuesta.objects.filter(
        pk=pk, estado=Respuesta.Estado.PUBLICADA,
        publicacion__estado=Publicacion.Estado.PUBLICADA,
    ).exclude(autor=usuario).first()


def publicacion_para_guardar(usuario, pk):
    """Se guarda lo que se ve: lo publicado y lo propio en moderación."""
    return Publicacion.objects.filter(
        _visibles_para(usuario), pk=pk
    ).first()


def publicacion_para_mostrar(usuario, pk):
    """Una publicación con sus votos y respuestas, como en la lista."""
    return publicaciones(usuario).filter(pk=pk).first()


def publicacion_visible(pk):
    """Publicación sobre la que se puede votar, responder o denunciar."""
    return Publicacion.objects.filter(
        pk=pk, estado=Publicacion.Estado.PUBLICADA
    ).first()


def publicacion_propia(usuario, pk):
    """Publicación que ``usuario`` escribió y puede editar o eliminar."""
    return Publicacion.objects.filter(
        pk=pk, autor=usuario, estado__in=Publicacion.ESTADOS_GESTIONABLES
    ).select_related("instituto", "adjunto").defer(
        "adjunto__contenido"
    ).first()


def adjunto_visible(pk, usuario=None, *, es_equipo=False):
    """Archivo de una publicación a la vista. El equipo ve todos."""
    adjuntos = AdjuntoPublicacion.objects.filter(pk=pk)
    if not es_equipo:
        adjuntos = adjuntos.filter(
            publicacion__in=Publicacion.objects.filter(
                _visibles_para(usuario)
            )
        )
    return adjuntos.first()


def foto_de_autor(autor_id, usuario=None):
    """Foto de perfil de quien participa en la comunidad, o None.

    Es pública solo si tiene algún aporte a la vista (una publicación, o
    una respuesta en una publicación visible). La propia se ve siempre:
    hace falta para los aportes en moderación.
    """
    es_propia = (
        usuario is not None and usuario.is_authenticated
        and usuario.pk == autor_id
    )
    fotos = AvatarUsuario.objects.filter(usuario_id=autor_id)
    if not es_propia:
        fotos = fotos.filter(
            Exists(Publicacion.objects.filter(
                autor_id=autor_id, estado=Publicacion.Estado.PUBLICADA
            ))
            | Exists(Respuesta.objects.filter(
                autor_id=autor_id, estado=Respuesta.Estado.PUBLICADA,
                publicacion__estado=Publicacion.Estado.PUBLICADA,
            ))
        )
    return fotos.first()


# ---------------------------------------------------------------------
# Moderación (panel del equipo)
# ---------------------------------------------------------------------
FILTROS_MODERACION = {
    "pendientes": ("En moderación", Q(estado=Publicacion.Estado.PENDIENTE)),
    "denunciadas": ("Con denuncias", Q(denuncias_sin_revisar__gt=0)),
    "ocultas": ("Ocultas", Q(estado=Publicacion.Estado.OCULTA)),
    "publicadas": ("Publicadas", Q(estado=Publicacion.Estado.PUBLICADA)),
    "rechazadas": ("Rechazadas", Q(estado=Publicacion.Estado.RECHAZADA)),
}
FILTRO_MODERACION_INICIAL = "pendientes"
MODERACION_POR_PAGINA = 15
MAXIMO_RESPUESTAS_PENDIENTES = 30


def _con_denuncias(queryset):
    return queryset.annotate(
        denuncias_sin_revisar=Count(
            "denuncias", filter=Q(denuncias__revisada=False), distinct=True
        )
    )


def cola_moderacion(filtro=FILTRO_MODERACION_INICIAL):
    """Publicaciones para moderar, con sus denuncias sin revisar."""
    _, condicion = FILTROS_MODERACION.get(
        filtro, FILTROS_MODERACION[FILTRO_MODERACION_INICIAL]
    )
    return (
        _con_denuncias(Publicacion.objects.all())
        .filter(condicion)
        .select_related("autor", "instituto", "carrera", "moderada_por",
                        "adjunto")
        .defer("adjunto__contenido")
        .prefetch_related(
            Prefetch(
                "denuncias",
                queryset=Denuncia.objects.filter(revisada=False),
                to_attr="denuncias_pendientes",
            )
        )
        .order_by("-denuncias_sin_revisar", "creada_en")
    )


def acciones_publicacion(publicacion):
    """Botones de una publicación de ``cola_moderacion``, en orden.

    Los mismos que muestra ``web/panel_moderacion.html``.
    """
    Estado = Publicacion.Estado
    acciones = []
    if publicacion.estado != Estado.PUBLICADA:
        acciones.append("publicar")
    if publicacion.estado != Estado.RECHAZADA:
        acciones.append("rechazar")
    if publicacion.denuncias_sin_revisar:
        if publicacion.estado != Estado.OCULTA:
            acciones.append("ocultar")
        acciones.append("desestimar")
    acciones.append("eliminar")
    return acciones


def respuestas_pendientes():
    """Las que esperan al equipo: solo las que tienen denuncias sin revisar.

    Siguen publicadas o, si llegaron al umbral, en moderación. Una
    respuesta sin denuncias nunca llega acá.
    """
    return (
        _con_denuncias(Respuesta.objects.all())
        .filter(
            estado__in=(Respuesta.Estado.PUBLICADA,
                        Respuesta.Estado.PENDIENTE),
            denuncias_sin_revisar__gt=0,
        )
        .select_related("autor", "publicacion")
        .prefetch_related(
            Prefetch(
                "denuncias",
                queryset=DenunciaRespuesta.objects.filter(revisada=False),
                to_attr="denuncias_pendientes",
            )
        )
        .order_by("-denuncias_sin_revisar", "creada_en")
    )


def resumen_moderacion():
    """Contadores de las pestañas de moderación (dos consultas)."""
    Estado = Publicacion.Estado
    totales = Publicacion.objects.aggregate(
        pendientes=Count("pk", filter=Q(estado=Estado.PENDIENTE)),
        denunciadas=Count("pk", filter=Exists(
            Denuncia.objects.filter(publicacion=OuterRef("pk"),
                                    revisada=False)
        )),
        ocultas=Count("pk", filter=Q(estado=Estado.OCULTA)),
    )
    totales["respuestas"] = respuestas_pendientes().count()
    totales["por_revisar"] = (
        totales["pendientes"] + totales["denunciadas"] + totales["respuestas"]
    )
    return totales


def pagina_moderacion(filtro="", pagina=1):
    """Todo lo que muestra la pestaña Moderación (web y app).

    Un filtro desconocido cae en «En moderación» y una página que ya no
    existe, en la más cercana.
    """
    if filtro not in FILTROS_MODERACION:
        filtro = FILTRO_MODERACION_INICIAL
    resumen = resumen_moderacion()
    paginador = Paginator(cola_moderacion(filtro), MODERACION_POR_PAGINA)
    if filtro in resumen:
        paginador.count = resumen[filtro]  # ya contado: no se repite
    return {
        "filtro": filtro,
        "filtros": [
            (clave, etiqueta, resumen.get(clave))
            for clave, (etiqueta, _) in FILTROS_MODERACION.items()
        ],
        "resumen": resumen,
        "pagina": paginador.get_page(pagina),
        "respuestas": list(
            respuestas_pendientes()[:MAXIMO_RESPUESTAS_PENDIENTES]
        ) if resumen["respuestas"] else [],
    }
