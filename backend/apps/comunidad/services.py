"""Escrituras de la app comunidad (decisión 04, Sección 6.2)."""
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Denuncia, Publicacion, Relacion, Respuesta, Voto

# Cantidad de denuncias que oculta una publicación hasta su revisión.
UMBRAL_DENUNCIAS = 3
MINIMO_CARACTERES = 20
RESENA_REPETIDA = "Ya publicaste una reseña de este instituto."

# Acciones del panel del equipo (web y app), por tipo de objeto.
ACCIONES_MODERACION = {
    "publicacion": {"publicar", "rechazar", "ocultar", "desestimar",
                    "eliminar"},
    "respuesta": {"publicar", "rechazar", "eliminar"},
}
ACCION_NO_VALIDA = "Acción de moderación no válida."
ELEMENTO_INEXISTENTE = "Ese elemento ya no existe."


def crear_publicacion(autor, *, tipo, titulo, texto, relacion,
                      categoria="", instituto=None, puntaje=None):
    """Crea una consulta o reseña. Queda en moderación."""
    titulo = (titulo or "").strip()
    texto = (texto or "").strip()
    errores = {}
    if not titulo:
        errores["titulo"] = "Escribí un título."
    if len(texto) < MINIMO_CARACTERES:
        errores["texto"] = (
            f"Contá un poco más (mínimo {MINIMO_CARACTERES} caracteres)."
        )
    if tipo == Publicacion.Tipo.RESENA:
        categoria = ""
        if instituto is None:
            errores["instituto"] = "Elegí el instituto que reseñás."
        if puntaje not in range(1, 6):
            errores["puntaje"] = "Elegí un puntaje de 1 a 5."
        if instituto is not None and Publicacion.objects.filter(
            autor=autor, instituto=instituto, tipo=Publicacion.Tipo.RESENA
        ).exists():
            errores["instituto"] = RESENA_REPETIDA
    elif tipo == Publicacion.Tipo.CONSULTA:
        instituto, puntaje = None, None
        if categoria not in Publicacion.Categoria.values:
            errores["categoria"] = "Elegí una categoría."
    else:
        errores["tipo"] = "Tipo de publicación desconocido."
    if relacion not in Relacion.values:
        errores["relacion"] = "Indicá tu relación con el tema."
    if errores:
        raise ValidationError(errores)
    try:
        with transaction.atomic():
            return Publicacion.objects.create(
                autor=autor, tipo=tipo, categoria=categoria, titulo=titulo,
                texto=texto, relacion=relacion, instituto=instituto,
                puntaje=puntaje,
            )
    except IntegrityError as error:  # carrera de dos envíos simultáneos
        raise ValidationError({"instituto": RESENA_REPETIDA}) from error


def responder(publicacion, autor, *, texto, relacion):
    """Agrega una respuesta (queda en moderación)."""
    texto = (texto or "").strip()
    if publicacion.estado != Publicacion.Estado.PUBLICADA:
        raise ValidationError("No se puede responder esta publicación.")
    if len(texto) < 5:
        raise ValidationError({"texto": "Escribí una respuesta."})
    if relacion not in Relacion.values:
        raise ValidationError({"relacion": "Indicá tu relación."})
    return Respuesta.objects.create(
        publicacion=publicacion, autor=autor, texto=texto, relacion=relacion
    )


def alternar_voto(publicacion, usuario):
    """Vota o quita el voto. Devuelve True si quedó votada."""
    if publicacion.estado != Publicacion.Estado.PUBLICADA:
        raise ValidationError("No se puede votar esta publicación.")
    borrados, _ = Voto.objects.filter(
        publicacion=publicacion, usuario=usuario
    ).delete()
    if borrados:
        return False
    Voto.objects.get_or_create(publicacion=publicacion, usuario=usuario)
    return True


def denunciar(publicacion, usuario, *, motivo=""):
    """Registra una denuncia (una por usuario).

    Al llegar a ``UMBRAL_DENUNCIAS`` la publicación se oculta hasta que el
    equipo la revise. Devuelve True si la denuncia es nueva.
    """
    with transaction.atomic():
        _, creada = Denuncia.objects.get_or_create(
            publicacion=publicacion, usuario=usuario,
            defaults={"motivo": (motivo or "")[:200]},
        )
        if creada and publicacion.estado == Publicacion.Estado.PUBLICADA:
            pendientes = publicacion.denuncias.filter(revisada=False).count()
            if pendientes >= UMBRAL_DENUNCIAS:
                publicacion.estado = Publicacion.Estado.OCULTA
                publicacion.save(update_fields=["estado"])
    return creada


def moderar_publicaciones(publicaciones, *, admin, aprobar):
    """Aprueba o rechaza publicaciones. Devuelve la cantidad."""
    estado = (
        Publicacion.Estado.PUBLICADA if aprobar
        else Publicacion.Estado.RECHAZADA
    )
    ids = list(publicaciones.values_list("pk", flat=True))
    with transaction.atomic():
        cantidad = Publicacion.objects.filter(pk__in=ids).update(
            estado=estado, moderada_por=admin, moderada_en=timezone.now()
        )
        # Al revisar, las denuncias pendientes quedan atendidas.
        Denuncia.objects.filter(publicacion_id__in=ids).update(revisada=True)
    return cantidad


def moderar_respuestas(respuestas, *, aprobar):
    estado = (
        Respuesta.Estado.PUBLICADA if aprobar else Respuesta.Estado.RECHAZADA
    )
    ids = list(respuestas.values_list("pk", flat=True))
    return Respuesta.objects.filter(pk__in=ids).update(estado=estado)


def ocultar_publicaciones(publicaciones, *, admin):
    """Oculta sin borrar (ej. denuncia aceptada). Devuelve la cantidad."""
    ids = list(publicaciones.values_list("pk", flat=True))
    with transaction.atomic():
        cantidad = Publicacion.objects.filter(pk__in=ids).update(
            estado=Publicacion.Estado.OCULTA, moderada_por=admin,
            moderada_en=timezone.now(),
        )
        Denuncia.objects.filter(publicacion_id__in=ids).update(revisada=True)
    return cantidad


def desestimar_denuncias(denuncias):
    """Marca denuncias como revisadas sin tocar la publicación."""
    ids = list(denuncias.values_list("pk", flat=True))
    return Denuncia.objects.filter(pk__in=ids, revisada=False).update(
        revisada=True
    )


def eliminar(queryset):
    """Borra publicaciones, respuestas o denuncias (en cascada).

    Devuelve la cantidad de objetos del modelo pedido que se borraron.
    """
    ids = list(queryset.values_list("pk", flat=True))
    _, por_modelo = queryset.model.objects.filter(pk__in=ids).delete()
    return por_modelo.get(queryset.model._meta.label, 0)


def moderar(objeto, pk, accion, *, admin):
    """Aplica una acción del panel y devuelve el mensaje para el equipo.

    Es la misma para ``/panel/moderacion/`` y para la app. Devuelve
    ``None`` si el elemento ya no existe y lanza ``ValidationError`` si la
    acción no corresponde a ese tipo de objeto.
    """
    if accion not in ACCIONES_MODERACION.get(objeto, ()):
        raise ValidationError(ACCION_NO_VALIDA)
    if objeto == "respuesta":
        return _moderar_respuesta(pk, accion)
    return _moderar_publicacion(pk, accion, admin)


def _moderar_respuesta(pk, accion):
    respuestas = Respuesta.objects.filter(pk=pk)
    if not respuestas.exists():
        return None
    if accion == "eliminar":
        eliminar(respuestas)
        return "Respuesta eliminada."
    aprobar = accion == "publicar"
    moderar_respuestas(respuestas, aprobar=aprobar)
    return "Respuesta publicada." if aprobar else "Respuesta rechazada."


def _moderar_publicacion(pk, accion, admin):
    publicaciones = Publicacion.objects.filter(pk=pk)
    publicacion = publicaciones.first()
    if publicacion is None:
        return None
    titulo = f"«{publicacion.titulo}»"
    if accion == "eliminar":
        eliminar(publicaciones)
        return f"{titulo} eliminada junto con sus respuestas y denuncias."
    if accion == "ocultar":
        ocultar_publicaciones(publicaciones, admin=admin)
        return f"{titulo} quedó oculta."
    if accion == "desestimar":
        desestimar_denuncias(publicacion.denuncias.all())
        return f"Denuncias de {titulo} desestimadas."
    aprobar = accion == "publicar"
    moderar_publicaciones(publicaciones, admin=admin, aprobar=aprobar)
    return f"{titulo} {'publicada' if aprobar else 'rechazada'}."
