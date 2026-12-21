"""Rutas del sitio web con plantillas de Django."""
from django.urls import path

from . import (
    views,
    views_activacion,
    views_consultas,
    views_derechos,
    views_favoritos,
    views_google,
    views_institucional,
    views_monitoreo,
    views_planes,
    views_solicitudes,
    views_test,
)

app_name = "web"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("buscar/", views.buscar, name="buscar"),
    path("carreras/<int:pk>/", views.ficha_carrera, name="ficha_carrera"),
    path(
        "carreras/<int:pk>/favorito/",
        views_favoritos.alternar_favorito,
        name="alternar_favorito",
    ),
    path(
        "carreras/<int:pk>/solicitar-informacion/",
        views_favoritos.solicitar_informacion,
        name="solicitar_informacion",
    ),
    path(
        "institutos/<int:pk>/",
        views.ficha_instituto,
        name="ficha_instituto",
    ),
    # Test vocacional RIASEC con devolución por IA (RF07, RF08, RF21)
    path(
        "test-vocacional/",
        views_test.test_vocacional,
        name="test_vocacional",
    ),
    path(
        "test-vocacional/resultados/<int:pk>/",
        views_test.test_resultado_guardado,
        name="test_resultado_guardado",
    ),
    path(
        "test-vocacional/resultados/<int:pk>/regenerar/",
        views_test.test_resultado_regenerar,
        name="test_resultado_regenerar",
    ),
    path(
        "test-vocacional/resultados/<int:pk>/borrar/",
        views_test.test_resultado_borrar,
        name="test_resultado_borrar",
    ),
    # Comunidad: consultas y reseñas (decisión 04)
    path("comunidad/", views.comunidad, name="comunidad"),
    path(
        "comunidad/notificaciones/",
        views.comunidad_notificaciones,
        name="comunidad_notificaciones",
    ),
    path(
        "comunidad/notificaciones/leidas/",
        views.comunidad_notificaciones_leidas,
        name="comunidad_notificaciones_leidas",
    ),
    path(
        "comunidad/notificaciones/<int:pk>/",
        views.comunidad_notificacion,
        name="comunidad_notificacion",
    ),
    path(
        "comunidad/publicar/",
        views.comunidad_publicar,
        name="comunidad_publicar",
    ),
    path(
        "comunidad/adjuntos/<int:pk>/",
        views.comunidad_adjunto,
        name="comunidad_adjunto",
    ),
    path(
        "comunidad/autores/<int:pk>/foto/",
        views.comunidad_foto_autor,
        name="comunidad_foto_autor",
    ),
    path(
        "comunidad/<int:pk>/editar/",
        views.comunidad_editar,
        name="comunidad_editar",
    ),
    path(
        "comunidad/<int:pk>/eliminar/",
        views.comunidad_eliminar,
        name="comunidad_eliminar",
    ),
    path(
        "comunidad/<int:pk>/guardar/",
        views.comunidad_guardar,
        name="comunidad_guardar",
    ),
    path(
        "comunidad/<int:pk>/votar/",
        views.comunidad_votar,
        name="comunidad_votar",
    ),
    path(
        "comunidad/<int:pk>/responder/",
        views.comunidad_responder,
        name="comunidad_responder",
    ),
    path(
        "comunidad/<int:pk>/denunciar/",
        views.comunidad_denunciar,
        name="comunidad_denunciar",
    ),
    # Panel de revisión del catálogo (solo equipo)
    path("panel/", views.panel, name="panel"),
    path(
        "panel/carreras/<int:pk>/",
        views.panel_carrera,
        name="panel_carrera",
    ),
    path(
        "panel/moderacion/",
        views.panel_moderacion,
        name="panel_moderacion",
    ),
    # Panel institucional de solo lectura (RF25, CU22)
    path(
        "panel/instituto/",
        views_institucional.panel_instituto,
        name="panel_instituto",
    ),
    path(
        "panel/instituto/exportar/",
        views_institucional.exportar_csv,
        name="panel_instituto_exportar",
    ),
    # Bandeja de consultas de estudiantes del instituto.
    path(
        "panel/instituto/consultas/",
        views_consultas.panel_consultas,
        name="panel_instituto_consultas",
    ),
    path(
        "panel/instituto/consultas/<int:pk>/",
        views_consultas.panel_consulta,
        name="panel_instituto_consulta",
    ),
    # Plan y suscripción del instituto (Mercado Pago, Checkout Pro).
    path(
        "panel/instituto/planes/",
        views_planes.planes_instituto,
        name="panel_instituto_planes",
    ),
    path(
        "panel/instituto/planes/retorno/<str:resultado>/",
        views_planes.retorno_pago,
        name="panel_instituto_planes_retorno",
    ),
    path(
        "panel/instituto/planes/cancelar/",
        views_planes.cancelar_plan,
        name="panel_instituto_plan_cancelar",
    ),
    path(
        "panel/instituto/planes/mantener/",
        views_planes.mantener_plan,
        name="panel_instituto_plan_mantener",
    ),
    path(
        "panel/instituto/planes/pagos/<int:pk>/",
        views_planes.comprobante_pago,
        name="panel_instituto_comprobante",
    ),
    path(
        "panel/instituto/planes/<slug:codigo>/",
        views_planes.confirmar_plan,
        name="panel_instituto_plan_confirmar",
    ),
    path(
        "pagos/mercadopago/webhook/",
        views_planes.webhook_mercadopago,
        name="mercadopago_webhook",
    ),
    path(
        "panel/monitoreo/",
        views_monitoreo.panel_monitoreo,
        name="panel_monitoreo",
    ),
    path(
        "panel/solicitudes/",
        views_solicitudes.panel_solicitudes,
        name="panel_solicitudes",
    ),
    path(
        "panel/solicitudes/<int:pk>/",
        views_solicitudes.panel_solicitud,
        name="panel_solicitud",
    ),
    path(
        "comunidad/respuestas/<int:pk>/editar/",
        views.comunidad_respuesta_editar,
        name="comunidad_respuesta_editar",
    ),
    path(
        "comunidad/respuestas/<int:pk>/eliminar/",
        views.comunidad_respuesta_eliminar,
        name="comunidad_respuesta_eliminar",
    ),
    path(
        "comunidad/respuestas/<int:pk>/denunciar/",
        views.comunidad_respuesta_denunciar,
        name="comunidad_respuesta_denunciar",
    ),
    path("terminos/", views.terminos, name="terminos"),
    path("privacidad/", views.privacidad, name="privacidad"),
    # Cuenta
    path("ingresar/", views.ingresar, name="ingresar"),
    path("registrarse/", views.registrarse, name="registrarse"),
    path("ingresar/google/", views.ingresar_google, name="ingresar_google"),
    path(
        "registrarse/google/",
        views.registrarse_google,
        name="registrarse_google",
    ),
    # Activación de la cuenta por correo (registro con contraseña).
    path(
        "registrarse/revisa-tu-correo/",
        views_activacion.activacion_enviada,
        name="activacion_enviada",
    ),
    path(
        "registrarse/reenviar-activacion/",
        views_activacion.reenviar_activacion,
        name="reenviar_activacion",
    ),
    path(
        "cuenta/activar/<str:token>/",
        views_activacion.activar_cuenta,
        name="activar_cuenta",
    ),
    # «Continuar con Google» (OAuth 2.0 con redirección). La URL de
    # vuelta va en «URI de redireccionamiento autorizados» del cliente.
    path(
        "accounts/google/login/",
        views_google.google_iniciar,
        name="google_iniciar",
    ),
    path(
        "accounts/google/login/callback/",
        views_google.google_callback,
        name="google_callback",
    ),
    path("salir/", views.salir, name="salir"),
    path("perfil/", views.perfil, name="perfil"),
    path(
        "perfil/contrasena/",
        views.perfil_contrasena,
        name="perfil_contrasena",
    ),
    path("perfil/foto/", views.foto_perfil, name="foto_perfil"),
    path(
        "perfil/foto/guardar/",
        views.guardar_foto_perfil,
        name="foto_perfil_guardar",
    ),
    path(
        "perfil/foto/quitar/",
        views.quitar_foto_perfil,
        name="foto_perfil_quitar",
    ),
    # Ley 25.326: acceso y supresión de los datos (RF12, CU10).
    path(
        "perfil/mis-datos/",
        views_derechos.descargar_mis_datos,
        name="descargar_mis_datos",
    ),
    path(
        "perfil/eliminar-cuenta/",
        views_derechos.eliminar_cuenta,
        name="eliminar_cuenta",
    ),
    path(
        "mis-favoritos/", views_favoritos.mis_favoritos, name="mis_favoritos"
    ),
    path(
        "mis-favoritos/solicitudes/<int:pk>/revocar/",
        views_favoritos.revocar_solicitud,
        name="revocar_solicitud",
    ),
    # Hilo de consultas con el instituto (leads).
    path(
        "mis-consultas/", views_consultas.mis_consultas, name="mis_consultas"
    ),
    path(
        "mis-consultas/<int:pk>/",
        views_consultas.mi_consulta,
        name="mi_consulta",
    ),
    path(
        "mis-consultas/<int:pk>/cerrar/",
        views_consultas.cerrar_consulta,
        name="cerrar_consulta",
    ),
    # Enlace del correo del instituto: responde sin registrarse.
    path(
        "interacciones/consulta/<uuid:token>/",
        views_consultas.consulta_instituto,
        name="consulta_instituto",
    ),
    path(
        "cuenta/recuperar/",
        views.recuperar_contrasena,
        name="recuperar_contrasena",
    ),
    # Enlace del correo de recuperación (apps.cuentas.servicios).
    path(
        "cuenta/restablecer/<uidb64>/<token>/",
        views.RestablecerContrasenaView.as_view(),
        name="restablecer_contrasena",
    ),
]
