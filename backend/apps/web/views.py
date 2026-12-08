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
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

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
)
from apps.cuentas import derechos, google, servicios
from apps.cuentas.models import AvatarUsuario
from apps.estadisticas import selectors as estadisticas_selectors
from apps.estadisticas import services as estadisticas_services
from apps.interacciones import services as interacciones_services
from apps.monitoreo import selectors as monitoreo_selectors
from apps.trazabilidad.services import (
    guardar_formset_auditado,
    instantanea_desde_db,
    registrar_cambios,
)
from apps.vocacional import selectors as vocacional_selectors
from apps.vocacional.ia.devolucion import Devolucion

from .context_processors import es_equipo, es_lector_institucional
from .forms import (
    INPUT_CONTRASENA,
    DeclaracionesGoogleForm,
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
# Orden del listado del panel de revisión.
OPCIONES_ORDEN_PANEL = [
    ("recientes", "Más recientes"),
    ("nombre", "Carrera (A – Z)"),
    ("-nombre", "Carrera (Z – A)"),
    ("instituto", "Instituto (A – Z)"),
    ("-instituto", "Instituto (Z – A)"),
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
        Carrera.objects.filter(estado=PUBLICADA)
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
            "interesados": estadisticas_selectors.interes_carrera(carrera),
            "umbral": estadisticas_selectors.umbral_minimo(),
            "es_favorita": interacciones_services.es_favorita(
                request.user, carrera
            ),
            "acepta_leads": interacciones_services.acepta_leads(
                carrera.instituto
            ),
            "lead_activo": interacciones_services.lead_activo(
                request.user, carrera
            ),
        },
    )


def ficha_instituto(request, pk):
    instituto = get_object_or_404(
        Instituto.objects.annotate(
            cantidad_carreras=Count(
                "carreras", filter=Q(carreras__estado=PUBLICADA)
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
            "interesados": estadisticas_selectors.interes_instituto(
                instituto
            ),
            "umbral": estadisticas_selectors.umbral_minimo(),
            "acepta_leads": interacciones_services.acepta_leads(instituto),
        },
    )


# ---------------------------------------------------------------------
# Comunidad: consultas y reseñas (decisión 04)
# ---------------------------------------------------------------------
TEMAS_POPULARES = [
    "Enfermería", "Trabajar y estudiar", "Profesorados", "Programación",
    "Inscripción 2027",
]


def comunidad(request, form=None):
    categoria = request.GET.get("categoria", "")
    texto = request.GET.get("q", "")
    orden = request.GET.get("orden", "recientes")
    publicaciones = comunidad_selectors.publicaciones(
        request.user, categoria=categoria, texto=texto, orden=orden
    )
    pagina = Paginator(publicaciones, 10).get_page(request.GET.get("page"))
    for publicacion in pagina.object_list:
        publicacion.alias_autor = alias(publicacion.autor)
        for respuesta in publicacion.respuestas_visibles:
            respuesta.alias_autor = alias(respuesta.autor)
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
            "votadas": comunidad_selectors.ids_votados(
                request.user, [p.pk for p in pagina.object_list]
            ),
            "form": form or PublicacionForm(),
            "abrir_formulario": form is not None,
            "relaciones": Relacion.choices,
            "temas": TEMAS_POPULARES,
            "querystring": sin_pagina.urlencode(),
            "volver": request.get_full_path(),
        },
        status=400 if form is not None else 200,
    )


def _volver_a_comunidad(request, ancla=""):
    destino = _destino_seguro(request, reverse("web:comunidad"))
    return redirect(f"{destino}{ancla}")


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_publicar(request):
    form = PublicacionForm(request.POST)
    if form.is_valid():
        try:
            comunidad_services.crear_publicacion(
                request.user, **form.cleaned_data
            )
        except ValidationError as error:
            for campo, errores in error.message_dict.items():
                for mensaje in errores:
                    form.add_error(
                        campo if campo in form.fields else None, mensaje
                    )
        else:
            messages.success(
                request,
                "Publicación enviada. Se verá para todos después de la "
                "moderación (hasta 72 h).",
            )
            return redirect("web:comunidad")
    return comunidad(request, form=form)


def _publicacion_o_404(pk):
    publicacion = comunidad_selectors.publicacion_visible(pk)
    if publicacion is None:
        raise Http404("Publicación no disponible.")
    return publicacion


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_votar(request, pk):
    publicacion = _publicacion_o_404(pk)
    comunidad_services.alternar_voto(publicacion, request.user)
    return _volver_a_comunidad(request, f"#publicacion-{pk}")


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_responder(request, pk):
    publicacion = _publicacion_o_404(pk)
    try:
        comunidad_services.responder(
            publicacion, request.user,
            texto=request.POST.get("texto", ""),
            relacion=request.POST.get("relacion", ""),
        )
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(
            request,
            "Respuesta enviada. Se verá para todos después de la moderación.",
        )
    return _volver_a_comunidad(request, f"#publicacion-{pk}")


@login_required(login_url="web:ingresar")
@require_POST
def comunidad_denunciar(request, pk):
    publicacion = _publicacion_o_404(pk)
    nueva = comunidad_services.denunciar(
        publicacion, request.user, motivo=request.POST.get("motivo", "")
    )
    messages.info(
        request,
        "Gracias. El equipo revisa las denuncias en un plazo máximo de 72 h."
        if nueva else "Ya habías denunciado esta publicación.",
    )
    return _volver_a_comunidad(request)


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
            request, "Esa sección es solo para el equipo de EstuGuia."
        )
        return redirect("web:inicio")

    return envoltura


def _publicar_desde_panel(request):
    # "Publicar" de una fila publica solo esa carrera, aunque haya otras
    # casillas marcadas; el botón general publica las marcadas.
    elegida = request.POST.get("publicar_una", "")
    valores = [elegida] if elegida else request.POST.getlist("carreras")
    ids = [int(i) for i in valores if i.isdigit()]
    if not ids:
        messages.warning(request, "Seleccioná al menos una carrera.")
        return
    resultado = catalogo_services.publicar_carreras(
        catalogo_selectors.carreras_para_revisar().filter(pk__in=ids),
        admin=request.user,
    )
    if resultado.publicadas:
        messages.success(
            request,
            f"{resultado.publicadas} carrera(s) publicada(s) y "
            "verificada(s) hoy. Ya se ven en el buscador.",
        )
    for carrera, faltantes in resultado.incompletas[:5]:
        messages.warning(
            request,
            f"No se publicó «{carrera.nombre}»: falta {', '.join(faltantes)}."
            " Completalo con «Completar datos».",
        )
    if len(resultado.incompletas) > 5:
        messages.warning(
            request,
            f"Y {len(resultado.incompletas) - 5} carrera(s) más sin "
            "publicar por falta de datos.",
        )


@solo_equipo
def panel(request):
    if request.method == "POST":
        _publicar_desde_panel(request)
        return redirect(_destino_seguro(request, reverse("web:panel")))

    estado = request.GET.get("estado", "")
    texto = request.GET.get("q", "")
    solo_incompletas = request.GET.get("incompletas") == "1"
    orden = request.GET.get("orden", "recientes")
    if orden not in dict(OPCIONES_ORDEN_PANEL):
        orden = "recientes"
    carreras = catalogo_selectors.carreras_para_revisar(
        estado=estado, texto=texto, solo_incompletas=solo_incompletas,
        orden=orden,
    )
    pagina = Paginator(carreras, 25).get_page(request.GET.get("page"))
    resumen = catalogo_selectors.resumen_catalogo()
    sin_pagina = request.GET.copy()
    sin_pagina.pop("page", None)
    return render(
        request,
        "web/panel.html",
        {
            "pagina": pagina,
            "resumen": resumen,
            "alertas": monitoreo_selectors.resumen_alertas(),
            "estado": estado,
            "estados": [
                ("", "Todas", resumen["borradores"] + resumen["publicadas"]),
                ("borrador", "Borrador", resumen["borradores"]),
                ("publicada", "Publicada", resumen["publicadas"]),
            ],
            "q": texto,
            "solo_incompletas": solo_incompletas,
            "orden": orden,
            "opciones_orden": OPCIONES_ORDEN_PANEL,
            "resumen_moderacion": comunidad_selectors.resumen_moderacion(),
            "listas_para_publicar": (
                resumen["borradores"] - resumen["incompletas"]
            ),
            "querystring": sin_pagina.urlencode(),
            "volver": request.get_full_path(),
        },
    )


# ---------------------------------------------------------------------
# Editor de carreras del panel (mismas reglas y auditoría que el admin)
# ---------------------------------------------------------------------
def _guardar_carrera(request, form, ofertas, periodos):
    """Guarda carrera, ofertas y períodos auditando cada cambio (RF15)."""
    with transaction.atomic():
        carrera = form.save(commit=False)
        fuente_nueva = form.nueva_fuente()
        if fuente_nueva is not None:
            fuente_nueva.save()
            carrera.fuente = fuente_nueva
        anteriores = instantanea_desde_db(carrera)
        carrera.save()
        registrar_cambios(
            carrera, anteriores, admin=request.user, fuente=carrera.fuente
        )
        guardar_formset_auditado(
            ofertas, admin=request.user, fuente_padre=carrera.fuente
        )

        def completar_fuente(periodo):
            if periodo.fuente_id is None:
                periodo.fuente = carrera.fuente

        guardar_formset_auditado(
            periodos, admin=request.user, fuente_padre=carrera.fuente,
            antes_de_guardar=completar_fuente,
        )
    return carrera


@solo_equipo
def panel_carrera(request, pk):
    carrera = get_object_or_404(
        Carrera.objects.select_related("instituto", "area", "fuente"), pk=pk
    )
    volver = _destino_seguro(request, reverse("web:panel"))
    accion = request.POST.get("accion", "guardar")

    if request.method == "POST" and accion == "baja":
        catalogo_services.dar_de_baja_carreras(
            Carrera.objects.filter(pk=carrera.pk), admin=request.user
        )
        messages.success(
            request,
            f"«{carrera.nombre}» quedó dada de baja: ya no se muestra.",
        )
        return redirect(volver)

    datos = request.POST if request.method == "POST" else None
    quiere_publicar = accion == "publicar"
    form = CarreraPanelForm(
        datos, instance=carrera, quiere_publicar=quiere_publicar
    )
    ofertas = OfertasFormSet(datos, instance=carrera, prefix="ofertas")
    periodos = PeriodosFormSet(datos, instance=carrera, prefix="periodos")

    if datos is not None:
        if form.is_valid() and ofertas.is_valid() and periodos.is_valid():
            carrera = _guardar_carrera(request, form, ofertas, periodos)
            if quiere_publicar:
                ya_publicada = carrera.estado == Carrera.Estado.PUBLICADA
                catalogo_services.publicar_carreras(
                    Carrera.objects.filter(pk=carrera.pk), admin=request.user
                )
                messages.success(
                    request,
                    f"«{carrera.nombre}» guardada y verificada hoy."
                    if ya_publicada else
                    f"«{carrera.nombre}» guardada, publicada y verificada "
                    "hoy. Ya se ve en el buscador.",
                )
            else:
                messages.success(request, "Cambios guardados y auditados.")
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
ACCIONES_MODERACION = {
    "publicacion": {"publicar", "rechazar", "ocultar", "desestimar",
                    "eliminar"},
    "respuesta": {"publicar", "rechazar", "eliminar"},
}


def _moderar(request, objeto, pk, accion):
    """Aplica una acción de moderación y devuelve el mensaje."""
    if objeto == "respuesta":
        respuestas = Respuesta.objects.filter(pk=pk)
        if not respuestas.exists():
            return None
        if accion == "eliminar":
            comunidad_services.eliminar(respuestas)
            return "Respuesta eliminada."
        aprobar = accion == "publicar"
        comunidad_services.moderar_respuestas(respuestas, aprobar=aprobar)
        return "Respuesta publicada." if aprobar else "Respuesta rechazada."

    publicaciones = Publicacion.objects.filter(pk=pk)
    publicacion = publicaciones.first()
    if publicacion is None:
        return None
    titulo = f"«{publicacion.titulo}»"
    if accion == "eliminar":
        comunidad_services.eliminar(publicaciones)
        return f"{titulo} eliminada junto con sus respuestas y denuncias."
    if accion == "ocultar":
        comunidad_services.ocultar_publicaciones(
            publicaciones, admin=request.user
        )
        return f"{titulo} quedó oculta."
    if accion == "desestimar":
        comunidad_services.desestimar_denuncias(publicacion.denuncias.all())
        return f"Denuncias de {titulo} desestimadas."
    aprobar = accion == "publicar"
    comunidad_services.moderar_publicaciones(
        publicaciones, admin=request.user, aprobar=aprobar
    )
    return f"{titulo} {'publicada' if aprobar else 'rechazada'}."


@solo_equipo
def panel_moderacion(request):
    volver = reverse("web:panel_moderacion")
    if request.method == "POST":
        objeto = request.POST.get("objeto", "")
        accion = request.POST.get("accion", "")
        pk = request.POST.get("pk", "")
        if accion in ACCIONES_MODERACION.get(objeto, ()) and pk.isdigit():
            mensaje = _moderar(request, objeto, int(pk), accion)
            if mensaje:
                messages.success(request, mensaje)
            else:
                messages.warning(request, "Ese elemento ya no existe.")
        else:
            messages.error(request, "Acción de moderación no válida.")
        return redirect(_destino_seguro(request, volver))

    filtro = request.GET.get("filtro", "pendientes")
    if filtro not in comunidad_selectors.FILTROS_MODERACION:
        filtro = "pendientes"
    pagina = Paginator(
        comunidad_selectors.cola_moderacion(filtro), 15
    ).get_page(request.GET.get("page"))
    for publicacion in pagina.object_list:
        publicacion.alias_autor = alias(publicacion.autor)
    respuestas = list(comunidad_selectors.respuestas_pendientes()[:30])
    for respuesta in respuestas:
        respuesta.alias_autor = alias(respuesta.autor)
    resumen = comunidad_selectors.resumen_moderacion()
    return render(
        request,
        "web/panel_moderacion.html",
        {
            "pagina": pagina,
            "filtro": filtro,
            "filtros": [
                (clave, etiqueta, resumen.get(clave))
                for clave, (etiqueta, _) in
                comunidad_selectors.FILTROS_MODERACION.items()
            ],
            "respuestas": respuestas,
            "resumen_moderacion": resumen,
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
    if es_lector_institucional(usuario):
        messages.success(
            request,
            f"Hola, {usuario.nombre or usuario.email}. Este es el panel de "
            "estadísticas de tu instituto (solo lectura).",
        )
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
        return redirect("web:activacion_enviada")
    return render(
        request,
        "web/cuenta/ingresar.html",
        {"form": form, "modo": "registro"},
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
    return render(
        request,
        "web/cuenta/perfil.html",
        {
            "form": form,
            "historial": _historial_test(request.user),
            "puede_eliminarse": derechos.puede_eliminarse(request.user),
            "frase_confirmacion": derechos.FRASE_CONFIRMACION,
        },
        status=400 if form.errors else 200,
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
    """Foto de la usuaria de la sesión (no se exponen las de otras)."""
    foto = AvatarUsuario.objects.filter(usuario=request.user).first()
    if foto is None:
        raise Http404("Sin foto de perfil.")
    respuesta = HttpResponse(
        bytes(foto.imagen), content_type=foto.tipo_contenido
    )
    # La URL cambia con cada foto (?v=N): se puede guardar en caché.
    respuesta["Cache-Control"] = "private, max-age=31536000, immutable"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta
