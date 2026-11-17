"""Django Admin de la app interacciones (lo personaliza agus)."""
from django.contrib import admin, messages

from . import services
from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    """Solicitudes de información: solo lectura, con reenvío (CU08, 5a).

    Los leads los generan los estudiantes con su consentimiento; el equipo
    no los crea ni los edita.
    """

    list_display = (
        "id", "carrera", "instituto", "estado", "consentimiento_en",
        "revocado_en",
    )
    list_filter = ("estado",)
    search_fields = ("carrera__nombre", "carrera__instituto__nombre")
    list_select_related = ("carrera__instituto",)
    readonly_fields = (
        "usuario", "carrera", "consentimiento_en", "revocado_en", "estado",
    )
    actions = ["reenviar"]

    @admin.display(description="instituto")
    def instituto(self, lead):
        return lead.carrera.instituto

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.action(description="Reenviar las solicitudes seleccionadas")
    def reenviar(self, request, queryset):
        enviados = sum(
            services.enviar_lead(lead)
            for lead in queryset.filter(estado__in=services.ESTADOS_A_ENVIAR)
        )
        self.message_user(
            request,
            f"Se enviaron {enviados} solicitud(es). Las enviadas o "
            "revocadas no se reenvían.",
            messages.SUCCESS if enviados else messages.WARNING,
        )
