"""Vistas del sitio web (plantillas de Django + Tailwind).

La web usa sesión de Django (cookies); la app Android usa la API con JWT.
Ambas comparten las reglas de ``apps.cuentas.servicios`` y los filtros
del catálogo (``apps.api.catalogo.filtros``).

Diseño: wireframe interactivo de ESTUGUIA
(docs/diseno/wireframe/estuguia_wireframe.html). Cada pestaña del
wireframe es una página: inicio, buscar, test vocacional, comunidad y
panel (solo equipo).
"""
from collections import OrderedDict
from functools import wraps
from urllib.parse import quote, urlencode

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.http import (
    Http404,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseNotModified,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import (
    content_disposition_header,
    url_has_allowed_host_and_scheme,
)
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import (
    require_GET,
    require_http_methods,
    require_POST,
)

from apps.api.catalogo.filtros import (
    RANGOS_DURACION,
    CarreraFiltroSerializer,
    filtrar_carreras,
)
from apps.catalogo import selectors as catalogo_selectors
from apps.catalogo import services as catalogo_services
from apps.catalogo.models import (
    Carrera,
    Instituto,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
from apps.comunidad import selectors as comunidad_selectors
from apps.comunidad import services as comunidad_services
from apps.comunidad.models import (
    Publicacion,
    Relacion,
    Respuesta,
    alias,
    iniciales,
)
from apps.cuentas import avatar, derechos, google, servicios
from apps.cuentas.models import AvatarUsuario
from apps.estadisticas import selectors as estadisticas_selectors
from apps.estadisticas import services as estadisticas_services
from apps.interacciones import selectors as interacciones_selectors
from apps.interacciones import services as interacciones_services
from apps.monitoreo import selectors as monitoreo_selectors
from apps.vocacional import selectors as vocacional_selectors
from apps.vocacional.ia.devolucion import Devolucion

from .context_processors import es_equipo, es_lector_institucional
from .forms import (
    INPUT_CONTRASENA,
    ContrasenaForm,
    DeclaracionesGoogleForm,
    EditarPublicacionForm,
    LoginForm,
    PerfilForm,
    PublicacionForm,
    RecuperarContrasenaForm,
    RegistroForm,
)
from .forms_panel import CarreraPanelForm, OfertasFormSet, PeriodosFormSet

PUBLICADA = Carrera.Estado.PUBLICADA
BACKEND_SESION = "django.contrib.auth.backends.ModelBackend"
SESION_GOOGLE = "registro_google"
# Correo de la cuenta recién registrada que espera activación.
SESION_ACTIVACION = "activacion_email"
# Confirmación de la tarjeta «Seguridad» (se muestra una sola vez).
SESION_CONTRASENA = "contrasena_guardada"

# Opciones de los filtros del buscador (valor, etiqueta).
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


# Grupos de casillas del buscador: (parámetro, título, opciones).
GRUPOS_FILTROS = [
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


def _grupos_de_filtros(request):
    """Casillas del buscador con su estado (marcada o no)."""
    grupos = []
    for nombre, titulo, opciones in GRUPOS_FILTROS:
        elegidas = request.GET.getlist(nombre)
        grupos.append(
            {
                "nombre": nombre,
                "titulo": titulo,
                "opciones": [
                    {
                        "valor": valor,
                        "etiqueta": etiqueta,
                        "marcada": valor in elegidas,
                    }
                    for valor, etiqueta in opciones
                ],
            }
        )
    return grupos


def _inicio_de(usuario):
    """Adónde va cada cuenta al ingresar si no pidió otra página."""
    if es_equipo(usuario):
        return reverse("web:panel")
    if es_lector_institucional(usuario):
        return reverse("web:panel_instituto")
    return reverse("web:buscar")


def _destino_seguro(request, por_defecto):
    destino = request.POST.get("next") or request.GET.get("next")
    if destino and url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return destino
    return por_defecto


# ---------------------------------------------------------------------
# Páginas públicas
# ---------------------------------------------------------------------
# Burbujas del hero del inicio (texto que se busca).
BURBUJAS = [
    ("Análisis de Sistemas", "AnálisisDeSistemas", "text-brand-600"),
    ("Enfermería", "Enfermería", "text-emerald-600"),
    ("Diseño", "DiseñoGráfico", "text-indigoSoft-600"),
    ("Profesorado", "Profesorados", "text-amber-600"),
    ("Administración", "Administración", "text-brand-600"),
    ("Gastronomía", "Gastronomía", "text-rose-500"),
]


def inicio(request):
    return render(
        request,
        "web/inicio.html",
        {
            "areas": catalogo_selectors.areas_con_publicadas()[:6],
            "destacadas": catalogo_selectors.carreras_destacadas(),
            "total_publicadas": catalogo_selectors.total_publicadas(),
            "burbujas": BURBUJAS,
            **_popularidad_inicio(request),
        },
    )


def _popularidad_inicio(request):
    """RF13: secciones de popularidad del inicio (con umbral)."""
    zona = estadisticas_selectors.zona_para(request)
    return {
        "mas_guardadas": estadisticas_selectors.mas_guardadas_semana(4),
        "en_tendencia": estadisticas_selectors.en_tendencia(zona, 4),
        "zona_tendencia": zona,
    }


def _agrupar_por_instituto(carreras):
    """Agrupa las carreras de la página por instituto, en orden."""
    grupos = OrderedDict()
    for carrera in carreras:
        grupos.setdefault(carrera.instituto_id, {
            "instituto": carrera.instituto, "carreras": [],
        })["carreras"].append(carrera)
    return list(grupos.values())


def buscar(request):
    """RF04: búsqueda y filtros, sin necesidad de registrarse."""
    estadisticas_services.registrar_busqueda(request)  # CU03
    filtros = CarreraFiltroSerializer(data=request.GET)
    datos = dict(filtros.validated_data) if filtros.is_valid() else {}
    if datos.get("provincia"):
        datos["provincia"] = [
            p for zona in datos["provincia"]
            for p in PROVINCIAS_POR_ZONA.get(zona, [zona])
        ]
    carreras = filtrar_carreras(
        Carrera.objects.filter(estado=PUBLICADA).select_related(
            "instituto", "area"
        ),
        datos,
    ).prefetch_related(
        Prefetch(
            "ofertas",
            queryset=OfertaSede.objects.select_related("sede__localidad"),
        )
    )
    pagina = Paginator(carreras, 12).get_page(request.GET.get("page"))
    zona = estadisticas_selectors.zona_para(
        request, request.GET.getlist("provincia")
    )
    estadisticas_selectors.insignias(pagina.object_list, zona)

    # Querystring sin "page" para armar los links de paginación.
    sin_pagina = request.GET.copy()
    sin_pagina.pop("page", None)

    return render(
        request,
        "web/buscar.html",
        {
            "pagina": pagina,
            "institutos": _agrupar_por_instituto(pagina.object_list),
            "total": pagina.paginator.count,
            "filtros_invalidos": not filtros.is_valid(),
            "q": request.GET.get("q", ""),
            "grupos": _grupos_de_filtros(request),
            "areas": catalogo_selectors.areas_con_publicadas(),
            "area_elegida": datos.get("area"),
            "orden": datos.get("orden", "nombre"),
            "opciones_orden": OPCIONES_ORDEN,
            "hay_filtros": any(
                request.GET.getlist(nombre) for nombre, _, _ in GRUPOS_FILTROS
            ) or "area" in datos,
            "querystring": sin_pagina.urlencode(),
            "zona_tendencia": zona,
            "en_tendencia": estadisticas_selectors.en_tendencia(zona, 5),
        },
    )


def ficha_carrera(request, pk):
    """RF05 / CU04: ficha de la carrera con fuente y verificación."""
    carrera = get_object_or_404(
        interacciones_selectors.carreras_para_ficha(
            Carrera.objects.filter(estado=PUBLICADA), request.user
        )
        .select_related("instituto", "area", "fuente")
        .prefetch_related(
            Prefetch(
                "ofertas",
                queryset=OfertaSede.objects.select_related(
                    "sede__localidad"
                ).order_by("sede__localidad__nombre", "sede__direccion"),
            ),
            Prefetch(
                "periodos_inscripcion",
                queryset=PeriodoInscripcion.objects.select_related("fuente"),
            ),
        ),
        pk=pk,
    )
    estadisticas_services.registrar_vista(request, carrera=carrera)
    estadisticas_selectors.insignias(
        [carrera], estadisticas_selectors.zona_para(request)
    )
    return render(
        request,
        "web/ficha_carrera.html",
        {
            "carrera": carrera,
            "interesados": estadisticas_selectors.si_supera_umbral(
                carrera.personas_interesadas
            ),
            "umbral": estadisticas_selectors.umbral_minimo(),
            "es_favorita": carrera.es_favorita,
            "acepta_leads": carrera.acepta_leads,
            "lead_activo": (
                interacciones_services.lead_activo(request.user, carrera)
                if carrera.tiene_lead_activo else None
            ),
        },
    )


def ficha_instituto(request, pk):
    instituto = get_object_or_404(
        interacciones_selectors.institutos_para_ficha(
            Instituto.objects.annotate(
                cantidad_carreras=Count(
                    "carreras", filter=Q(carreras__estado=PUBLICADA)
                )
            )
        )
        .filter(cantidad_carreras__gt=0)
        .prefetch_related(
            Prefetch(
                "sedes", queryset=Sede.objects.select_related("localidad")
            ),
            Prefetch(
                "carreras",
                queryset=Carrera.objects.filter(estado=PUBLICADA)
                .select_related("area")
                .order_by("nombre"),
                to_attr="carreras_publicadas",
            ),
        ),
        pk=pk,
    )
    estadisticas_services.registrar_vista(request, instituto=instituto)
    return render(
        request,
        "web/ficha_instituto.html",
        {
            "instituto": instituto,
            # Total sin umbral, igual que en el panel del instituto.
            "interesados": instituto.personas_interesadas,
            "acepta_leads": instituto.acepta_leads,
        },
    )


# ---------------------------------------------------------------------
# Comunidad: consultas y reseñas (decisión 04)
# ---------------------------------------------------------------------
# Filtro «Guardadas» de la comunidad: va en ``categoria``, como «Reseñas».
FILTRO_GUARDADAS = "guardadas"


def _url_sin_busqueda(request):
    """La comunidad sin el texto buscado, con la categoría y el orden."""
    filtros = {
        clave: request.GET[clave] for clave in ("categoria", "orden")
        if request.GET.get(clave)
    }
    url = reverse("web:comunidad")
    return f"{url}?{urlencode(filtros)}" if filtros else url


def _temas_populares(texto, categoria, orden):
    """Chips de temas: buscan el tema o, si ya está activo, lo quitan.

    Conservan la categoría y el orden elegidos.
    """
    buscado = comunidad_selectors.sin_tildes(texto).split()
    temas = []
    for nombre in comunidad_selectors.TEMAS_POPULARES:
        activo = comunidad_selectors.sin_tildes(nombre).split() == buscado
        filtros = {
            "categoria": categoria, "q": "" if activo else nombre,
            "orden": orden,
        }
        temas.append({
            "nombre": nombre, "activo": activo,
            "url": f"?{urlencode(filtros)}",
        })
    return temas


def comunidad(request, form=None):
    categoria = request.GET.get("categoria", "")
    ver_guardadas = categoria == FILTRO_GUARDADAS
    if ver_guardadas and not request.user.is_authenticated:
        return redirect_to_login(
            request.get_full_path(), reverse("web:ingresar")
        )
    texto = request.GET.get("q", "")
    orden = request.GET.get("orden", "recientes")
    # Una sola publicación: la que se abrió desde una notificación.
    sola = request.GET.get("publicacion", "")
    sola = int(sola) if sola.isdigit() else None
    publicaciones = comunidad_selectors.publicaciones(
        request.user, categoria="" if ver_guardadas else categoria,
        texto=texto, orden=orden, solo_guardadas=ver_guardadas,
        publicacion=sola,
    )
    pagina = Paginator(publicaciones, 10).get_page(request.GET.get("page"))
    for publicacion in pagina.object_list:
        for aporte in [publicacion, *publicacion.respuestas_visibles]:
            aporte.alias_autor = alias(aporte.autor)
            aporte.iniciales_autor = iniciales(aporte.autor)
    sin_pagina = request.GET.copy()
    sin_pagina.pop("page", None)
    return render(
        request,
        "web/comunidad.html",
        {
            "pagina": pagina,
            "categorias": comunidad_selectors.CATEGORIAS,
            "categoria": categoria,
            "q": texto,
            "orden": orden,
            "publicacion_sola": sola,
            **comunidad_selectors.marcas(pagina.object_list),
            "filtro_guardadas": FILTRO_GUARDADAS,
            "form": form or PublicacionForm(),
            "abrir_formulario": form is not None,
            "relaciones": Relacion.choices,
            "temas": _temas_populares(texto, categoria, orden),
            "motivos_denuncia": comunidad_services.MOTIVOS_DENUNCIA,
            "url_sin_busqueda": _url_sin_busqueda(request),
            "querystring": sin_pagina.urlencode(),
            "volver": request.get_full_path(),
        },
        status=400 if form is not None else 200,
    )


def _respuesta_foto(request, foto):
    """Foto de perfil. El navegador la guarda, pero consulta si cambió.

    No alcanza con ``?v=N``: al quitar la foto la versión vuelve a cero y
    la siguiente repite la dirección de una anterior.
    """
    etag = f'"{foto.pk}-{foto.actualizado_en.timestamp()}"'
    if request.headers.get("If-None-Match") == etag:
        respuesta = HttpResponseNotModified()
    else:
        respuesta = HttpResponse(
            bytes(foto.imagen), content_type=foto.tipo_contenido
        )
    respuesta["ETag"] = etag
    respuesta["Cache-Control"] = "private, no-cache"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


@require_GET
def comunidad_foto_autor(request, pk):
    """Foto de perfil de quien publicó o respondió en la comunidad."""
    foto = comunidad_selectors.foto_de_autor(pk, request.user)
    if foto is None:
        raise Http404("Sin foto de perfil.")
    return _respuesta_foto(request, foto)


@require_GET
def comunidad_adjunto(request, pk):
    """Imagen o PDF de una publicación que se puede ver."""
    adjunto = comunidad_selectors.adjunto_visible(
        pk, request.user, es_equipo=es_equipo(request.user)
    )
    if adjunto is None:
        raise Http404("Archivo no disponible.")
    respuesta = HttpResponse(
        bytes(adjunto.contenido), content_type=adjunto.tipo_contenido
    )
    respuesta["Content-Disposition"] = content_disposition_header(
        False, adjunto.nombre
    )
    respuesta["Cache-Control"] = "private, max-age=3600"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


def _volver_a_comunidad(request, ancla=""):
    destino = _destino_seguro(request, reverse("web:comunidad"))
    return redirect(f"{destino}{ancla}")


def _agregar_errores(form, error):
    """Pasa al formulario los errores por campo de un servicio."""
    for campo, errores in error.message_dict.items():
        for mensaje in errores:
            form.add_error(campo if campo in form.fields else None, mensaje)


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_publicar(request):
    form = PublicacionForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            comunidad_services.crear_publicacion(
                request.user, publicar=True, **form.cleaned_data
            )
        except ValidationError as error:
            _agregar_errores(form, error)
        else:
            return redirect("web:comunidad")
    return comunidad(request, form=form)


def _publicacion_o_404(pk):
    publicacion = comunidad_selectors.publicacion_visible(pk)
    if publicacion is None:
        raise Http404("Publicación no disponible.")
    return publicacion


def _publicacion_propia_o_404(request, pk):
    """Las ajenas dan 404: solo el autor edita o elimina la suya."""
    publicacion = comunidad_selectors.publicacion_propia(request.user, pk)
    if publicacion is None:
        raise Http404("Publicación no disponible.")
    return publicacion


@login_required(login_url="web:ingresar")
@require_http_methods(["GET", "POST"])
def comunidad_editar(request, pk):
    publicacion = _publicacion_propia_o_404(request, pk)
    form = EditarPublicacionForm(
        request.POST or None,
        request.FILES or None,
        es_resena=publicacion.tipo == Publicacion.Tipo.RESENA,
        initial={
            "categoria": publicacion.categoria,
            "titulo": publicacion.titulo,
            "texto": publicacion.texto,
        },
    )
    if form.is_valid():
        try:
            comunidad_services.editar_publicacion(
                publicacion, request.user, **form.cleaned_data
            )
        except ValidationError as error:
            _agregar_errores(form, error)
        else:
            return _volver_a_comunidad(request, f"#publicacion-{pk}")
    return render(
        request,
        "web/comunidad_editar.html",
        {
            "form": form,
            "publicacion": publicacion,
            "volver": _destino_seguro(request, reverse("web:comunidad")),
        },
        status=400 if form.errors else 200,
    )


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_eliminar(request, pk):
    publicacion = _publicacion_propia_o_404(request, pk)
    comunidad_services.eliminar_propia(publicacion, request.user)
    return _volver_a_comunidad(request)


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_votar(request, pk):
    publicacion = _publicacion_o_404(pk)
    comunidad_services.alternar_voto(publicacion, request.user)
    return _volver_a_comunidad(request, f"#publicacion-{pk}")


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_guardar(request, pk):
    publicacion = comunidad_selectors.publicacion_para_guardar(
        request.user, pk
    )
    if publicacion is None:
        raise Http404("Publicación no disponible.")
    comunidad_services.alternar_guardada(publicacion, request.user)
    return _volver_a_comunidad(request, f"#publicacion-{pk}")


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_responder(request, pk):
    publicacion = _publicacion_o_404(pk)
    try:
        respuesta = comunidad_services.responder(
            publicacion, request.user,
            texto=request.POST.get("texto", ""),
            relacion=request.POST.get("relacion", ""),
        )
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
        return _volver_a_comunidad(request, f"#respuestas-{pk}")
    return _volver_a_comunidad(request, f"#respuesta-{respuesta.pk}")


@login_required(login_url="web:ingresar")
def comunidad_notificaciones(request):
    """Respuestas a publicaciones propias, la más nueva primero.

    Se ven en «Mis consultas», en la pestaña «Comunidad». Las cuentas
    institucionales no tienen esa bandeja: para ellas queda esta página.
    """
    if not es_lector_institucional(request.user):
        return redirect(f"{reverse('web:mis_consultas')}?seccion=comunidad")
    pagina = Paginator(
        comunidad_selectors.notificaciones(request.user), 20
    ).get_page(request.GET.get("page"))
    for notificacion in pagina.object_list:
        notificacion.alias_actor = alias(notificacion.actor)
    return render(
        request, "web/comunidad_notificaciones.html", {"pagina": pagina}
    )


@login_required(login_url="web:ingresar")
def comunidad_notificacion(request, pk):
    """Abre la publicación en la respuesta y marca el aviso como leído.

    Las notificaciones ajenas dan 404, como si no existieran.
    """
    notificacion = comunidad_services.marcar_notificacion_leida(
        request.user, pk
    )
    if notificacion is None:
        raise Http404("Notificación no disponible.")
    filtro = urlencode({"publicacion": notificacion.publicacion_id})
    return redirect(
        f"{reverse('web:comunidad')}?{filtro}"
        f"#respuesta-{notificacion.respuesta_id}"
    )


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_notificaciones_leidas(request):
    if comunidad_services.marcar_notificaciones_leidas(request.user):
        messages.success(request, "Marcaste todas como leídas.")
    return redirect(
        _destino_seguro(request, reverse("web:comunidad_notificaciones"))
    )


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_denunciar(request, pk):
    publicacion = _publicacion_o_404(pk)
    if publicacion.autor_id == request.user.pk:
        raise Http404("No se puede denunciar una publicación propia.")
    motivo = _motivo_denuncia(request)
    if motivo:
        comunidad_services.denunciar(
            publicacion, request.user, motivo=motivo
        )
    return _volver_a_comunidad(request, f"#publicacion-{pk}")


def _motivo_denuncia(request):
    """Motivo elegido y su detalle, o "" (con aviso) si falta."""
    motivo = request.POST.get("motivo", "")
    if motivo not in comunidad_services.MOTIVOS_DENUNCIA:
        messages.error(request, "Elegí un motivo para denunciar.")
        return ""
    detalle = request.POST.get("detalle", "").strip()
    return f"{motivo}: {detalle}" if detalle else motivo


def _respuesta_propia_o_404(request, pk):
    respuesta = comunidad_selectors.respuesta_propia(request.user, pk)
    if respuesta is None:
        raise Http404("Respuesta no disponible.")
    return respuesta


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_respuesta_editar(request, pk):
    respuesta = _respuesta_propia_o_404(request, pk)
    try:
        comunidad_services.editar_respuesta(
            respuesta, request.user, texto=request.POST.get("texto", "")
        )
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    return _volver_a_comunidad(request, f"#respuesta-{pk}")


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_respuesta_eliminar(request, pk):
    """Quien la escribió elimina la suya; el equipo, cualquiera."""
    if es_equipo(request.user):
        respuesta = get_object_or_404(Respuesta, pk=pk)
        comunidad_services.eliminar(Respuesta.objects.filter(pk=pk))
    else:
        respuesta = _respuesta_propia_o_404(request, pk)
        comunidad_services.eliminar_respuesta_propia(
            respuesta, request.user
        )
    return _volver_a_comunidad(
        request, f"#respuestas-{respuesta.publicacion_id}"
    )


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_respuesta_denunciar(request, pk):
    respuesta = comunidad_selectors.respuesta_para_denunciar(
        request.user, pk
    )
    if respuesta is None:
        raise Http404("Respuesta no disponible.")
    motivo = _motivo_denuncia(request)
    if motivo:
        comunidad_services.denunciar_respuesta(
            respuesta, request.user, motivo=motivo
        )
    return _volver_a_comunidad(request, f"#respuesta-{pk}")


# ---------------------------------------------------------------------
# Panel de revisión del catálogo (solo equipo; mismas reglas que el admin)
# ---------------------------------------------------------------------
def solo_equipo(vista):
    """Visitantes: al login. Cuentas sin permisos: al inicio, con aviso."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if es_equipo(request.user):
            return vista(request, *args, **kwargs)
        if not request.user.is_authenticated:
            return redirect_to_login(
                request.get_full_path(), reverse("web:ingresar")
            )
        messages.error(
            request, "Esa sección es solo para el equipo de EstuGuía."
        )
        return redirect("web:inicio")

    return envoltura


NIVEL_MENSAJE = {"exito": messages.SUCCESS, "aviso": messages.WARNING}


def _publicar_desde_panel(request):
    # "Publicar" de una fila publica solo esa carrera, aunque haya otras
    # casillas marcadas; el botón general publica las marcadas.
    elegida = request.POST.get("publicar_una", "")
    valores = [elegida] if elegida else request.POST.getlist("carreras")
    for nivel, texto in catalogo_services.publicar_desde_panel(
        [int(i) for i in valores if i.isdigit()], admin=request.user
    ):
        messages.add_message(request, NIVEL_MENSAJE[nivel], texto)


@solo_equipo
def panel(request):
    if request.method == "POST":
        _publicar_desde_panel(request)
        return redirect(_destino_seguro(request, reverse("web:panel")))

    datos = catalogo_selectors.pagina_revision(
        estado=request.GET.get("estado", ""),
        texto=request.GET.get("q", ""),
        solo_incompletas=request.GET.get("incompletas") == "1",
        orden=request.GET.get("orden", ""),
        pagina=request.GET.get("page"),
    )
    sin_pagina = request.GET.copy()
    sin_pagina.pop("page", None)
    return render(
        request,
        "web/panel.html",
        {
            **datos,
            "q": datos["texto"],
            "opciones_orden": catalogo_selectors.OPCIONES_ORDEN_PANEL,
            "alertas": monitoreo_selectors.resumen_alertas(),
            "resumen_moderacion": comunidad_selectors.resumen_moderacion(),
            "querystring": sin_pagina.urlencode(),
            "volver": request.get_full_path(),
        },
    )


# ---------------------------------------------------------------------
# Editor de carreras del panel (mismas reglas y auditoría que el admin)
# ---------------------------------------------------------------------
@solo_equipo
def panel_carrera(request, pk):
    carrera = get_object_or_404(
        Carrera.objects.select_related("instituto", "area", "fuente"), pk=pk
    )
    volver = _destino_seguro(request, reverse("web:panel"))
    accion = request.POST.get("accion", "guardar")

    if request.method == "POST" and accion == "baja":
        messages.success(request, catalogo_services.dar_de_baja_desde_editor(
            carrera, admin=request.user
        ))
        return redirect(volver)

    datos = request.POST if request.method == "POST" else None
    form = CarreraPanelForm(
        datos, instance=carrera, quiere_publicar=accion == "publicar"
    )
    ofertas = OfertasFormSet(datos, instance=carrera, prefix="ofertas")
    periodos = PeriodosFormSet(datos, instance=carrera, prefix="periodos")

    if datos is not None:
        if form.is_valid() and ofertas.is_valid() and periodos.is_valid():
            messages.success(request, catalogo_services.guardar_desde_editor(
                form, admin=request.user, ofertas=ofertas, periodos=periodos
            ))
            destino = reverse("web:panel_carrera", args=[carrera.pk])
            return redirect(f"{destino}?next={quote(volver)}")
        messages.error(request, "Revisá los campos marcados.")
        carrera.refresh_from_db()

    return render(
        request,
        "web/panel_carrera.html",
        {
            "carrera": carrera,
            "form": form,
            "ofertas": ofertas,
            "periodos": periodos,
            "faltan": carrera.campos_faltantes_para_publicar(),
            "volver": volver,
            "resumen_moderacion": comunidad_selectors.resumen_moderacion(),
            "alertas": monitoreo_selectors.resumen_alertas(),
        },
        status=400 if datos is not None else 200,
    )


# ---------------------------------------------------------------------
# Moderación de la comunidad desde el panel (mismas reglas que el admin)
# ---------------------------------------------------------------------
@solo_equipo
def panel_moderacion(request):
    volver = reverse("web:panel_moderacion")
    if request.method == "POST":
        pk = request.POST.get("pk", "")
        try:
            if not pk.isdigit():
                raise ValidationError(comunidad_services.ACCION_NO_VALIDA)
            mensaje = comunidad_services.moderar(
                request.POST.get("objeto", ""), int(pk),
                request.POST.get("accion", ""), admin=request.user,
            )
        except ValidationError as error:
            messages.error(request, error.message)
        else:
            if mensaje:
                messages.success(request, mensaje)
            else:
                messages.warning(
                    request, comunidad_services.ELEMENTO_INEXISTENTE
                )
        return redirect(_destino_seguro(request, volver))

    datos = comunidad_selectors.pagina_moderacion(
        request.GET.get("filtro", ""), request.GET.get("page")
    )
    for objeto in [*datos["pagina"].object_list, *datos["respuestas"]]:
        objeto.alias_autor = alias(objeto.autor)
    return render(
        request,
        "web/panel_moderacion.html",
        {
            "pagina": datos["pagina"],
            "filtro": datos["filtro"],
            "filtros": datos["filtros"],
            "respuestas": datos["respuestas"],
            "resumen_moderacion": datos["resumen"],
            "alertas": monitoreo_selectors.resumen_alertas(),
            "volver": request.get_full_path(),
        },
    )


def terminos(request):
    return render(request, "web/terminos.html")


def privacidad(request):
    return render(request, "web/privacidad.html")


# ---------------------------------------------------------------------
# Cuenta: ingresar, registrarse, Google, salir
# ---------------------------------------------------------------------
def _bienvenida_equipo(request, usuario):
    # Al lector institucional no se le muestra aviso: entra directo a su
    # panel de estadísticas.
    if es_equipo(usuario):
        messages.success(
            request,
            f"Hola, {usuario.nombre or usuario.email}. Desde el panel revisás "
            "el catálogo y moderás la comunidad.",
        )


def ingresar(request):
    if request.user.is_authenticated:
        return redirect(_inicio_de(request.user))
    form = LoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        login(request, form.usuario)
        if not form.cleaned_data["recordar"]:
            request.session.set_expiry(0)  # se cierra con el navegador
        _bienvenida_equipo(request, form.usuario)
        return redirect(_destino_seguro(request, _inicio_de(form.usuario)))
    return render(
        request,
        "web/cuenta/ingresar.html",
        {
            "form": form,
            "modo": "login",
            "next": request.POST.get("next") or request.GET.get("next", ""),
        },
    )


def registrarse(request):
    if request.user.is_authenticated:
        return redirect("web:perfil")
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        # La cuenta queda pendiente: se activa con el enlace del correo.
        request.session[SESION_ACTIVACION] = usuario.email
        if not usuario.activacion_enviada:
            messages.warning(
                request,
                "Creamos tu cuenta, pero no pudimos mandarte el correo de "
                "activación. Probá reenviarlo en unos minutos.",
            )
        return redirect("web:activacion_enviada")
    return render(
        request,
        "web/cuenta/ingresar.html",
        {
            "form": form,
            "modo": "registro",
            # Se conserva si pasa a «Iniciar sesión» o sigue con Google.
            "next": request.GET.get("next", ""),
        },
    )


@csrf_exempt  # Google usa su propio token CSRF (double-submit cookie).
@require_POST
def ingresar_google(request):
    """Recibe el ID token que Google Identity Services envía por POST."""
    token_csrf = request.POST.get("g_csrf_token")
    if not token_csrf or token_csrf != request.COOKIES.get("g_csrf_token"):
        return HttpResponseBadRequest("Token CSRF de Google inválido.")
    try:
        identidad = google.verificar_id_token(request.POST.get("credential"))
    except google.TokenGoogleInvalido as error:
        messages.error(request, str(error))
        return redirect("web:ingresar")
    return _ingresar_con_identidad(request, identidad, declaraciones=False)


def registrarse_google(request):
    """Cuenta nueva con Google: pide las declaraciones antes de crearla."""
    datos = request.session.get(SESION_GOOGLE)
    if not datos:
        return redirect("web:ingresar")
    form = DeclaracionesGoogleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        identidad = google.IdentidadGoogle(**datos)
        return _ingresar_con_identidad(request, identidad, declaraciones=True)
    return render(
        request,
        "web/cuenta/registrarse_google.html",
        {"form": form, "email": datos["email"]},
    )


def _ingresar_con_identidad(request, identidad, *, declaraciones,
                            destino=None):
    try:
        usuario, creado = servicios.ingresar_con_google(
            identidad,
            declara_mayor_18=declaraciones,
            acepta_terminos=declaraciones,
        )
    except servicios.FaltanDeclaraciones:
        request.session[SESION_GOOGLE] = {
            "sub": identidad.sub,
            "email": identidad.email,
            "nombre": identidad.nombre,
        }
        return redirect("web:registrarse_google")
    except servicios.ErrorCuenta as error:
        messages.error(request, error.mensaje)
        return redirect("web:ingresar")
    request.session.pop(SESION_GOOGLE, None)
    login(request, usuario, backend=BACKEND_SESION)
    if creado:
        messages.success(request, "¡Cuenta creada! Completá tu perfil.")
        return redirect("web:perfil")
    _bienvenida_equipo(request, usuario)
    return redirect(destino or _inicio_de(usuario))


@require_POST
def salir(request):
    logout(request)
    messages.info(request, "Cerraste sesión.")
    return redirect("web:inicio")


# ---------------------------------------------------------------------
# Recuperación de contraseña (RF02)
# ---------------------------------------------------------------------
def recuperar_contrasena(request):
    form = RecuperarContrasenaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        servicios.enviar_recuperacion_contrasena(form.cleaned_data["email"])
        messages.success(
            request,
            "Si el email está registrado, te enviamos un enlace para "
            "restablecer la contraseña.",
        )
        return redirect("web:ingresar")
    return render(request, "web/cuenta/recuperar.html", {"form": form})


class RestablecerContrasenaView(auth_views.PasswordResetConfirmView):
    """Enlace del correo: /cuenta/restablecer/<uidb64>/<token>/.

    Usa la vista de Django, que valida el token con el mismo generador que
    ``servicios.enviar_recuperacion_contrasena`` y lo saca de la URL
    antes de mostrar el formulario.
    """

    template_name = "web/cuenta/restablecer.html"
    success_url = reverse_lazy("web:ingresar")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for campo in form.fields.values():
            campo.widget.attrs["class"] = INPUT_CONTRASENA
        return form

    def form_valid(self, form):
        messages.success(
            self.request, "Tu contraseña se actualizó. Ya podés ingresar."
        )
        return super().form_valid(form)


# ---------------------------------------------------------------------
# Perfil (RF03)
# ---------------------------------------------------------------------
@login_required
def perfil(request):
    form = PerfilForm(
        request.POST or None, request.FILES or None, instance=request.user
    )
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "¡Listo! Guardamos tu perfil.")
            return redirect("web:perfil")
        # Los cambios no se guardaron: se muestra lo que tiene la base.
        request.user.refresh_from_db()
    return _pagina_perfil(request, form, ContrasenaForm(request.user))


@sensitive_post_parameters()
@login_required
def perfil_contrasena(request):
    """Cambia la contraseña, o crea la primera si ingresa con Google."""
    if request.method != "POST":
        return redirect("web:perfil")
    tenia_contrasena = request.user.has_usable_password()
    form = ContrasenaForm(request.user, request.POST)
    if not form.is_valid():
        return _pagina_perfil(
            request, PerfilForm(instance=request.user), form
        )
    form.save()
    # Sigue con la sesión abierta acá; las de otros navegadores se cierran.
    update_session_auth_hash(request, request.user)
    request.session[SESION_CONTRASENA] = (
        "Tu contraseña se actualizó." if tenia_contrasena
        else "¡Listo! Ya podés ingresar también con tu email y contraseña."
    )
    return redirect(reverse("web:perfil") + "#seguridad")


def _pagina_perfil(request, form, form_contrasena):
    return render(
        request,
        "web/cuenta/perfil.html",
        {
            "form": form,
            "form_contrasena": form_contrasena,
            "contrasena_guardada": request.session.pop(
                SESION_CONTRASENA, ""
            ),
            "historial": _historial_test(request.user),
            "puede_eliminarse": derechos.puede_eliminarse(request.user),
            "frase_confirmacion": derechos.FRASE_CONFIRMACION,
        },
        status=400 if form.errors or form_contrasena.errors else 200,
    )


def _historial_test(usuario):
    """Resultados del test con un resumen de áreas para el perfil."""
    resultados = list(vocacional_selectors.historial(usuario)[:20])
    for resultado in resultados:
        devolucion = Devolucion.desde_json(resultado.devolucion_ia)
        resultado.con_ia = bool(devolucion and devolucion.es_ia)
        resultado.areas_texto = ", ".join(
            a["nombre"] for a in (devolucion.areas if devolucion else [])
        )
    return resultados


@login_required
def foto_perfil(request):
    """Foto de la usuaria de la sesión (ver ``comunidad_foto_autor``)."""
    foto = AvatarUsuario.objects.filter(usuario=request.user).first()
    if foto is None:
        raise Http404("Sin foto de perfil.")
    return _respuesta_foto(request, foto)


@login_required
@require_POST
def guardar_foto_perfil(request):
    """Guarda la foto ya encuadrada en la página (ver ``perfil.js``)."""
    foto = request.FILES.get("foto")
    if foto is None:
        return JsonResponse({"error": "Elegí una foto."}, status=400)
    try:
        avatar.guardar_avatar(request.user, foto)
    except ValidationError as error:
        return JsonResponse({"error": " ".join(error.messages)}, status=400)
    return JsonResponse({"ok": True})


@login_required
@require_POST
def quitar_foto_perfil(request):
    avatar.quitar_avatar(request.user)
    return JsonResponse({"ok": True})
