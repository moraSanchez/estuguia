"""Permisos compartidos de la API."""
from rest_framework.permissions import BasePermission

from apps.interacciones.auditoria import puede_ver_leads


def es_equipo(usuario):
    """Equipo de EstuGuía: staff o superusuario activo.

    Misma regla que ``es_equipo`` de ``apps/web/context_processors.py``;
    el ``rol`` por sí solo no alcanza.
    """
    return bool(
        usuario is not None
        and usuario.is_authenticated
        and usuario.is_active
        and (usuario.is_staff or usuario.is_superuser)
    )


class EsEquipo(BasePermission):
    """Solo el equipo de EstuGuía, con la misma regla que ``/panel/``.

    Sin sesión responde 401 y, con una cuenta sin permisos, 403. El
    usuario se lee de la base en cada pedido: si se le quita el acceso,
    deja de entrar aunque su token siga vigente.
    """

    message = "Esa sección es solo para el equipo de EstuGuía."

    def has_permission(self, request, view):
        return es_equipo(request.user)


class PuedeVerLeads(BasePermission):
    """Permiso de Django para ver leads; se suma a ``EsEquipo``."""

    message = "No tenés permiso para ver las solicitudes de información."

    def has_permission(self, request, view):
        return puede_ver_leads(request.user)
