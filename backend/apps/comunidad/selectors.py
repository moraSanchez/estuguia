"""Lecturas de la app comunidad."""
from django.db.models import Count, Prefetch, Q

from .models import Publicacion, Respuesta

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
ORDENES = {"recientes": ("-creada_en",), "votadas": ("-cantidad_votos",
                                                     "-creada_en")}


def _visibles_para(usuario):
    """Publicadas para todos; las propias en moderación, para su autor."""
    filtro = Q(estado=Publicacion.Estado.PUBLICADA)
    if usuario is not None and usuario.is_authenticated:
        filtro |= Q(autor=usuario, estado=Publicacion.Estado.PENDIENTE)
    return filtro


def publicaciones(usuario=None, *, categoria="", texto="", orden="recientes"):
    """Publicaciones de la pestaña Comunidad, con votos y respuestas."""
    queryset = Publicacion.objects.filter(_visibles_para(usuario))
    if categoria == FILTRO_RESENAS:
        queryset = queryset.filter(tipo=Publicacion.Tipo.RESENA)
    elif categoria:
        queryset = queryset.filter(categoria=categoria)
    for palabra in (texto or "").split()[:5]:
        queryset = queryset.filter(
            Q(titulo__icontains=palabra) | Q(texto__icontains=palabra)
            | Q(instituto__nombre__icontains=palabra)
        )
    respuestas_visibles = Q(estado=Respuesta.Estado.PUBLICADA)
    if usuario is not None and usuario.is_authenticated:
        respuestas_visibles |= Q(
            autor=usuario, estado=Respuesta.Estado.PENDIENTE
        )
    return (
        queryset.select_related("autor", "instituto")
        .annotate(cantidad_votos=Count("votos", distinct=True))
        .prefetch_related(
            Prefetch(
                "respuestas",
                queryset=Respuesta.objects.filter(respuestas_visibles)
                .select_related("autor"),
                to_attr="respuestas_visibles",
            )
        )
        .order_by(*ORDENES.get(orden, ORDENES["recientes"]))
    )


def ids_votados(usuario, publicaciones_ids):
    if usuario is None or not usuario.is_authenticated:
        return set()
    return set(
        usuario.votos_comunidad.filter(
            publicacion_id__in=publicaciones_ids
        ).values_list("publicacion_id", flat=True)
    )


def publicacion_visible(pk):
    """Publicación sobre la que se puede votar, responder o denunciar."""
    return Publicacion.objects.filter(
        pk=pk, estado=Publicacion.Estado.PUBLICADA
    ).first()
