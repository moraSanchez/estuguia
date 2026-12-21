"""Escrituras de la app comunidad (decisión 04, Sección 6.2)."""
import logging

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, IntegrityError, transaction
from django.utils import timezone

from .models import (
    AdjuntoPublicacion,
    Denuncia,
    DenunciaRespuesta,
    NotificacionComunidad,
    Publicacion,
    PublicacionGuardada,
    Relacion,
    Respuesta,
    Voto,
)

logger = logging.getLogger(__name__)

# Cantidad de denuncias que oculta un aporte hasta su revisión.
UMBRAL_DENUNCIAS = 3
# Motivos que ofrece el sitio al denunciar.
MOTIVOS_DENUNCIA = [
    "Datos personales de terceros",
    "Insultos o agresión",
    "Publicidad / Spam",
    "Información falsa o fuera de tema",
]
RESENA_REPETIDA = "Ya publicaste una reseña de este instituto."
CARRERA_DE_OTRO_INSTITUTO = "Esa carrera no es del instituto elegido."

# Acciones del panel del equipo (web y app), por tipo de objeto.
ACCIONES_MODERACION = {
    "publicacion": {"publicar", "rechazar", "ocultar", "desestimar",
                    "eliminar"},
    "respuesta": {"publicar", "rechazar", "eliminar"},
}
ACCION_NO_VALIDA = "Acción de moderación no válida."
ELEMENTO_INEXISTENTE = "Ese elemento ya no existe."


def _errores_de_texto(titulo, texto, minimo=1):
    errores = {}
    if not titulo:
        errores["titulo"] = "Escribí un título."
    if not texto:
        errores["texto"] = "Escribí el detalle."
    elif len(texto) < minimo:
        errores["texto"] = (
            f"Contá un poco más (mínimo {minimo} caracteres)."
        )
    return errores


def crear_publicacion(autor, *, tipo, titulo, texto, relacion,
                      categoria="", instituto=None, puntaje=None,
                      carrera=None, adjunto=None, publicar=False,
                      minimo_texto=1):
    """Crea una consulta o reseña.

    Con ``publicar`` se ve para todos al instante (así publica el sitio);
    si no, queda en moderación (así publica la app). ``adjunto`` es un
    ``adjuntos.ArchivoListo``.

    Una consulta puede vincularse a un instituto o a una carrera; con la
    carrera queda vinculado también el instituto que la dicta.
    """
    titulo = (titulo or "").strip()
    texto = (texto or "").strip()
    errores = _errores_de_texto(titulo, texto, minimo_texto)
    if tipo == Publicacion.Tipo.RESENA:
        categoria, carrera = "", None
        if instituto is None:
            errores["instituto"] = "Elegí el instituto que reseñás."
        if puntaje not in range(1, 6):
            errores["puntaje"] = "Elegí un puntaje de 1 a 5."
        if instituto is not None and Publicacion.objects.filter(
            autor=autor, instituto=instituto, tipo=Publicacion.Tipo.RESENA
        ).exists():
            errores["instituto"] = RESENA_REPETIDA
    elif tipo == Publicacion.Tipo.CONSULTA:
        puntaje = None
        if carrera is not None:
            if instituto is not None and carrera.instituto_id != instituto.pk:
                errores["carrera"] = CARRERA_DE_OTRO_INSTITUTO
            instituto = carrera.instituto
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
            publicacion = Publicacion.objects.create(
                autor=autor, tipo=tipo, categoria=categoria, titulo=titulo,
                texto=texto, relacion=relacion, instituto=instituto,
                carrera=carrera, puntaje=puntaje,
                estado=(Publicacion.Estado.PUBLICADA if publicar
                        else Publicacion.Estado.PENDIENTE),
            )
            if adjunto is not None:
                _guardar_adjunto(publicacion, adjunto)
            return publicacion
    except IntegrityError as error:  # carrera de dos envíos simultáneos
        raise ValidationError({"instituto": RESENA_REPETIDA}) from error


def _guardar_adjunto(publicacion, adjunto):
    """Reemplaza el adjunto. Al cambiar el pk, cambia también su URL."""
    AdjuntoPublicacion.objects.filter(publicacion=publicacion).delete()
    AdjuntoPublicacion.objects.create(
        publicacion=publicacion, **adjunto._asdict()
    )


def _propia_para_gestionar(publicacion, usuario):
    """La publicación, bloqueada, si ``usuario`` la puede editar o borrar.

    Solo su autor y mientras la ve (publicada o en moderación): lo oculto
    por denuncias o rechazado lo resuelve el equipo desde su panel.
    """
    actual = Publicacion.objects.select_for_update().get(pk=publicacion.pk)
    if actual.autor_id != usuario.pk or (
        actual.estado not in Publicacion.ESTADOS_GESTIONABLES
    ):
        raise PermissionDenied("No podés modificar esta publicación.")
    return actual


@transaction.atomic
def editar_publicacion(publicacion, usuario, *, titulo, texto, categoria="",
                       adjunto=None, quitar_adjunto=False):
    """Guarda los cambios del autor. Devuelve True si hubo cambios.

    Los cambios se ven al instante; las denuncias sin revisar se conservan.
    Las reseñas no tienen categoría y conservan su instituto y su puntaje.
    """
    actual = _propia_para_gestionar(publicacion, usuario)
    nuevos = {
        "titulo": (titulo or "").strip(), "texto": (texto or "").strip(),
    }
    errores = _errores_de_texto(**nuevos)
    if actual.tipo == Publicacion.Tipo.CONSULTA:
        nuevos["categoria"] = categoria
        if categoria not in Publicacion.Categoria.values:
            errores["categoria"] = "Elegí una categoría."
    if errores:
        raise ValidationError(errores)
    hubo_archivo = adjunto is not None
    if hubo_archivo:
        _guardar_adjunto(actual, adjunto)
    elif quitar_adjunto:
        borrados, _ = AdjuntoPublicacion.objects.filter(
            publicacion=actual
        ).delete()
        hubo_archivo = bool(borrados)
    # Los formularios mandan los saltos de línea como \r\n.
    if not hubo_archivo and all(
        getattr(actual, campo).replace("\r\n", "\n")
        == valor.replace("\r\n", "\n")
        for campo, valor in nuevos.items()
    ):
        return False
    for campo, valor in nuevos.items():
        setattr(actual, campo, valor)
    actual.estado = Publicacion.Estado.PUBLICADA
    actual.moderada_por = actual.moderada_en = None
    actual.save(update_fields=[
        *nuevos, "estado", "moderada_por", "moderada_en",
    ])
    return True


@transaction.atomic
def eliminar_propia(publicacion, usuario):
    """Borra la publicación de su autor, con sus respuestas y votos."""
    _propia_para_gestionar(publicacion, usuario).delete()


def _errores_de_respuesta(texto):
    return {} if len(texto) >= 5 else {"texto": "Escribí una respuesta."}


def responder(publicacion, autor, *, texto, relacion):
    """Agrega una respuesta, a la vista de todos al instante (sitio y app).

    No pasa por moderación previa: el equipo solo revisa las denunciadas.
    """
    texto = (texto or "").strip()
    if publicacion.estado != Publicacion.Estado.PUBLICADA:
        raise ValidationError("No se puede responder esta publicación.")
    errores = _errores_de_respuesta(texto)
    if errores:
        raise ValidationError(errores)
    if relacion not in Relacion.values:
        raise ValidationError({"relacion": "Indicá tu relación."})
    with transaction.atomic():
        respuesta = Respuesta.objects.create(
            publicacion=publicacion, autor=autor, texto=texto,
            relacion=relacion, estado=Respuesta.Estado.PUBLICADA,
        )
        _notificar_respuesta(respuesta)
    return respuesta


def _notificar_respuesta(respuesta):
    """Avisa al autor de la publicación, salvo que se responda a sí mismo."""
    destinatario = respuesta.publicacion.autor_id
    if destinatario == respuesta.autor_id:
        return
    try:
        # Punto de guardado: si el aviso falla, la respuesta se guarda igual.
        with transaction.atomic():
            NotificacionComunidad.objects.get_or_create(
                destinatario_id=destinatario, respuesta=respuesta,
                defaults={
                    "actor_id": respuesta.autor_id,
                    "publicacion_id": respuesta.publicacion_id,
                },
            )
    except DatabaseError:
        logger.exception(
            "No se pudo crear la notificación de la respuesta %s.",
            respuesta.pk,
        )


def marcar_notificacion_leida(usuario, pk):
    """Marca leída la notificación ``pk`` de ``usuario`` al abrirla.

    También las otras de esa publicación: al abrirla se ven todas sus
    respuestas. Devuelve la notificación, o ``None`` si no es de
    ``usuario`` (nadie marca las ajenas) o ya no está a la vista.
    """
    notificacion = NotificacionComunidad.objects.visibles().filter(
        pk=pk, destinatario=usuario
    ).first()
    if notificacion is None:
        return None
    NotificacionComunidad.objects.filter(
        destinatario=usuario, publicacion_id=notificacion.publicacion_id,
        leida=False,
    ).update(leida=True)
    notificacion.leida = True
    return notificacion


def marcar_notificaciones_leidas(usuario):
    """«Marcar todas como leídas». Devuelve cuántas se marcaron."""
    return NotificacionComunidad.objects.filter(
        destinatario=usuario, leida=False
    ).update(leida=True)


def _respuesta_propia(respuesta, usuario):
    """La respuesta, bloqueada, si ``usuario`` la puede editar o borrar."""
    actual = Respuesta.objects.select_for_update().get(pk=respuesta.pk)
    if actual.autor_id != usuario.pk or (
        actual.estado not in Respuesta.ESTADOS_GESTIONABLES
    ):
        raise PermissionDenied("No podés modificar esta respuesta.")
    return actual


@transaction.atomic
def editar_respuesta(respuesta, usuario, *, texto):
    """Guarda el texto nuevo. El estado y las denuncias no cambian: lo
    publicado sigue publicado y lo que espera moderación, también."""
    actual = _respuesta_propia(respuesta, usuario)
    texto = (texto or "").strip()
    errores = _errores_de_respuesta(texto)
    if errores:
        raise ValidationError(errores)
    actual.texto = texto
    actual.save(update_fields=["texto"])


@transaction.atomic
def eliminar_respuesta_propia(respuesta, usuario):
    _respuesta_propia(respuesta, usuario).delete()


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


def alternar_guardada(publicacion, usuario):
    """Guarda o quita de guardadas. Devuelve True si quedó guardada."""
    borradas, _ = PublicacionGuardada.objects.filter(
        publicacion=publicacion, usuario=usuario
    ).delete()
    if borradas:
        return False
    PublicacionGuardada.objects.get_or_create(
        publicacion=publicacion, usuario=usuario
    )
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


@transaction.atomic
def denunciar_respuesta(respuesta, usuario, *, motivo=""):
    """Como ``denunciar``, para una respuesta.

    Al llegar a ``UMBRAL_DENUNCIAS`` vuelve a moderación: deja de verse
    hasta que el equipo la revise. Devuelve True si la denuncia es nueva.
    """
    actual = Respuesta.objects.select_for_update().get(pk=respuesta.pk)
    _, creada = DenunciaRespuesta.objects.get_or_create(
        respuesta=actual, usuario=usuario,
        defaults={"motivo": (motivo or "")[:200]},
    )
    if creada and actual.estado == Respuesta.Estado.PUBLICADA:
        pendientes = actual.denuncias.filter(revisada=False).count()
        if pendientes >= UMBRAL_DENUNCIAS:
            actual.estado = Respuesta.Estado.PENDIENTE
            actual.save(update_fields=["estado"])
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
    with transaction.atomic():
        cantidad = Respuesta.objects.filter(pk__in=ids).update(estado=estado)
        DenunciaRespuesta.objects.filter(respuesta_id__in=ids).update(
            revisada=True
        )
    return cantidad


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
    ya_publicada = respuestas.filter(
        estado=Respuesta.Estado.PUBLICADA
    ).exists()
    moderar_respuestas(respuestas, aprobar=aprobar)
    if aprobar and ya_publicada:
        return "Denuncias desestimadas: la respuesta sigue publicada."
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
