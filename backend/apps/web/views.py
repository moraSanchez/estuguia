"""Vistas del sitio web (plantillas de Django + Tailwind).

La web usa sesión de Django (cookies); la app Android usa la API con JWT.
Ambas comparten las reglas de ``apps.cuentas.servicios`` y los filtros
del catálogo (``apps.api.catalogo.filtros``).
"""
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponseBadRequest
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
from apps.catalogo.models import (
    Carrera,
    Instituto,
    OfertaSede,
    PeriodoInscripcion,
    Sede,
)
from apps.cuentas import google, servicios

from .forms import (
    INPUT_CONTRASENA,
    DeclaracionesGoogleForm,
    LoginForm,
    PerfilForm,
    RecuperarContrasenaForm,
    RegistroForm,
)

PUBLICADA = Carrera.Estado.PUBLICADA
BACKEND_SESION = "django.contrib.auth.backends.ModelBackend"
SESION_GOOGLE = "registro_google"

# Opciones de los filtros del buscador (valor, etiqueta).
OPCIONES_ZONA = [("CABA", "CABA"), ("Buenos Aires", "Prov. Buenos Aires")]
OPCIONES_TURNO = [("mañana", "Mañana"), ("tarde", "Tarde"), ("noche", "Noche")]
OPCIONES_ORDEN = [
    ("nombre", "Nombre (A - Z)"),
    ("-nombre", "Nombre (Z - A)"),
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
def inicio(request):
    return render(request, "web/inicio.html")


def buscar(request):
    """RF04: búsqueda y filtros, sin necesidad de registrarse."""
    filtros = CarreraFiltroSerializer(data=request.GET)
    datos = filtros.validated_data if filtros.is_valid() else {}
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

    # Querystring sin "page" para armar los links de paginación.
    sin_pagina = request.GET.copy()
    sin_pagina.pop("page", None)

    return render(
        request,
        "web/buscar.html",
        {
            "pagina": pagina,
            "total": pagina.paginator.count,
            "filtros_invalidos": not filtros.is_valid(),
            "q": request.GET.get("q", ""),
            "grupos": _grupos_de_filtros(request),
            "orden": datos.get("orden", "nombre"),
            "opciones_orden": OPCIONES_ORDEN,
            "hay_filtros": any(
                request.GET.getlist(nombre) for nombre, _, _ in GRUPOS_FILTROS
            ),
            "querystring": sin_pagina.urlencode(),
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
    return render(request, "web/ficha_carrera.html", {"carrera": carrera})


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
    return render(
        request, "web/ficha_instituto.html", {"instituto": instituto}
    )


def test_vocacional(request):
    return render(request, "web/test_vocacional.html")


def terminos(request):
    return render(request, "web/terminos.html")


def privacidad(request):
    return render(request, "web/privacidad.html")


# ---------------------------------------------------------------------
# Cuenta: ingresar, registrarse, Google, salir
# ---------------------------------------------------------------------
def ingresar(request):
    if request.user.is_authenticated:
        return redirect("web:buscar")
    form = LoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        login(request, form.usuario)
        if not form.cleaned_data["recordar"]:
            request.session.set_expiry(0)  # se cierra con el navegador
        return redirect(_destino_seguro(request, reverse("web:buscar")))
    return render(
        request,
        "web/cuenta/ingresar.html",
        {"form": form, "modo": "login", "next": request.GET.get("next", "")},
    )


def registrarse(request):
    if request.user.is_authenticated:
        return redirect("web:perfil")
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario, backend=BACKEND_SESION)
        messages.success(
            request,
            f"¡Gracias por sumarte, {form.cleaned_data['nombre']}! "
            "Completá tu perfil.",
        )
        return redirect("web:perfil")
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


def _ingresar_con_identidad(request, identidad, *, declaraciones):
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
    return redirect("web:buscar")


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
    form = PerfilForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "¡Listo! Guardamos tu perfil.")
        return redirect("web:buscar")
    return render(request, "web/cuenta/perfil.html", {"form": form})
