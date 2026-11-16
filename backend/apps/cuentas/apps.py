from django.apps import AppConfig
from django.db.models.signals import post_migrate


class CuentasConfig(AppConfig):
    name = "apps.cuentas"
    label = "cuentas"
    verbose_name = "Cuentas de usuario"

    def ready(self):
        from .seguridad_bd import activar_rls_tras_migrar

        # RLS en todas las tablas de public después de cada migrate.
        post_migrate.connect(
            activar_rls_tras_migrar,
            sender=self,
            dispatch_uid="cuentas_activar_rls",
        )
