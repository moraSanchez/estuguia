"""Rutas del panel del equipo: /api/v1/admin/"""
from django.urls import path

from . import views

app_name = "administracion"

urlpatterns = [
    path("resumen/", views.ResumenView.as_view(), name="resumen"),
    path("catalogo/", views.CatalogoView.as_view(), name="catalogo"),
    path(
        "catalogo/publicar/",
        views.PublicarCarrerasView.as_view(),
        name="publicar-carreras",
    ),
    path(
        "carreras/opciones/",
        views.OpcionesEditorView.as_view(),
        name="opciones-carrera",
    ),
    path("carreras/<int:pk>/", views.CarreraView.as_view(), name="carrera"),
    path(
        "carreras/<int:pk>/baja/",
        views.BajaCarreraView.as_view(),
        name="baja-carrera",
    ),
    path("moderacion/", views.ModeracionView.as_view(), name="moderacion"),
    path(
        "moderacion/publicaciones/<int:pk>/",
        views.ModerarPublicacionView.as_view(),
        name="moderar-publicacion",
    ),
    path(
        "moderacion/respuestas/<int:pk>/",
        views.ModerarRespuestaView.as_view(),
        name="moderar-respuesta",
    ),
    path("monitoreo/", views.MonitoreoView.as_view(), name="monitoreo"),
    path(
        "monitoreo/alertas/<int:pk>/",
        views.CerrarAlertaView.as_view(),
        name="cerrar-alerta",
    ),
    path(
        "monitoreo/fuentes/", views.FuentesView.as_view(), name="fuentes"
    ),
    path(
        "monitoreo/fuentes/importar/",
        views.ImportarSitiosView.as_view(),
        name="importar-sitios",
    ),
    path(
        "monitoreo/fuentes/<int:pk>/chequear/",
        views.ChequearFuenteView.as_view(),
        name="chequear-fuente",
    ),
    path("leads/", views.LeadsView.as_view(), name="leads"),
    path(
        "leads/reenviar/",
        views.ReenviarLeadsView.as_view(),
        name="reenviar-leads",
    ),
    path("leads/<int:pk>/", views.LeadView.as_view(), name="lead"),
    path("institutos/", views.InstitutosView.as_view(), name="institutos"),
    path(
        "institutos/opciones/",
        views.OpcionesInstitutoView.as_view(),
        name="opciones-instituto",
    ),
    path(
        "institutos/<int:pk>/", views.InstitutoView.as_view(), name="instituto"
    ),
    path(
        "institutos/<int:pk>/borrado/",
        views.BorradoInstitutoView.as_view(),
        name="borrado-instituto",
    ),
    path("convenios/", views.ConveniosView.as_view(), name="convenios"),
    path(
        "convenios/opciones/",
        views.OpcionesConvenioView.as_view(),
        name="opciones-convenio",
    ),
    path(
        "convenios/<int:pk>/", views.ConvenioView.as_view(), name="convenio"
    ),
    path(
        "convenios/<int:pk>/borrado/",
        views.BorradoConvenioView.as_view(),
        name="borrado-convenio",
    ),
]
