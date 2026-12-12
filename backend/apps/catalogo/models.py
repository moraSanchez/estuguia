"""Catálogo académico: institutos, sedes, carreras e inscripciones.

DER (Sección 14): LOCALIDAD, INSTITUTO, SEDE, AREA_ESTUDIO, CARRERA,
OFERTA_SEDE, PERIODO_INSCRIPCION, CONVENIO.
Extensiones: ver docs/decisiones/01-extensiones-der.md (B, C2).
"""
from datetime import timedelta

from django.core.validators import (
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.utils import timezone

# RF18 / Sección 5.3.5: un dato sin verificar en 6 meses se muestra como
# "Información pendiente de actualización".
PLAZO_VERIFICACION = timedelta(days=183)


class Localidad(models.Model):
    """Localidad y partido, usados para los filtros por zona."""

    nombre = models.CharField(max_length=120)
    partido = models.CharField(max_length=120)
    provincia = models.CharField(max_length=120)

    class Meta:
        db_table = "localidad"
        verbose_name = "localidad"
        verbose_name_plural = "localidades"
        ordering = ["provincia", "partido", "nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.partido}, {self.provincia})"


class Instituto(models.Model):
    """Institución de educación superior terciaria."""

    class Gestion(models.TextChoices):
        PRIVADA = "privada", "Privada"
        ESTATAL = "estatal", "Estatal"

    nombre = models.CharField(max_length=200)
    cue = models.CharField(
        "CUE",
        max_length=20,
        blank=True,
        help_text="Código Único de Establecimiento (código oficial).",
    )
    gestion = models.CharField(
        "tipo de gestión", max_length=10, choices=Gestion.choices
    )
    sitio_web = models.URLField(max_length=300, blank=True)
    convenio_activo = models.BooleanField(default=False)
    verificado_en = models.DateTimeField(null=True, blank=True)
    # Extensión C2 (RF11): canales oficiales públicos de contacto.
    email_contacto = models.EmailField(blank=True)
    telefono = models.CharField(max_length=50, blank=True)
    redes_sociales = models.JSONField(
        default=dict,
        blank=True,
        help_text='Ej.: {"instagram": "https://...", "facebook": "..."}',
    )

    class Meta:
        db_table = "instituto"
        verbose_name = "instituto"
        verbose_name_plural = "institutos"
        ordering = ["nombre"]
        # Decisión 03: el CUE identifica al instituto en el padrón oficial;
        # es único cuando está cargado.
        constraints = [
            models.UniqueConstraint(
                fields=["cue"],
                condition=~models.Q(cue=""),
                name="instituto_cue_unico",
            ),
        ]

    def __str__(self):
        return self.nombre


class Sede(models.Model):
    """Sede geolocalizada de un instituto."""

    instituto = models.ForeignKey(
        Instituto, on_delete=models.CASCADE, related_name="sedes"
    )
    direccion = models.CharField("dirección", max_length=255)
    localidad = models.ForeignKey(
        Localidad, on_delete=models.PROTECT, related_name="sedes"
    )
    lat = models.DecimalField(
        "latitud", max_digits=9, decimal_places=6, null=True, blank=True
    )
    lng = models.DecimalField(
        "longitud", max_digits=9, decimal_places=6, null=True, blank=True
    )
    # Decisión 03: CUE + anexo del padrón oficial (9 dígitos). Permite
    # reimportar el padrón sin duplicar sedes.
    cueanexo = models.CharField(
        "CUE-anexo",
        max_length=9,
        unique=True,
        null=True,
        blank=True,
        validators=[RegexValidator(r"^\d{9}$", "Debe tener 9 dígitos.")],
        help_text="CUE (7 dígitos) + anexo (2 dígitos) del padrón oficial.",
    )

    class Meta:
        db_table = "sede"
        verbose_name = "sede"
        verbose_name_plural = "sedes"
        ordering = ["instituto", "direccion"]

    def __str__(self):
        return f"{self.instituto} — {self.direccion}"


class AreaEstudio(models.Model):
    """Área de estudio vinculada a las dimensiones RIASEC del test."""

    nombre = models.CharField(max_length=120, unique=True)
    codigo_riasec = models.CharField(
        "código RIASEC",
        max_length=3,
        validators=[
            RegexValidator(
                r"^[RIASEC]{1,3}$",
                "Combinación de 1 a 3 letras RIASEC (R, I, A, S, E, C).",
            )
        ],
    )

    class Meta:
        db_table = "area_estudio"
        verbose_name = "área de estudio"
        verbose_name_plural = "áreas de estudio"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.codigo_riasec})"


class Carrera(models.Model):
    """Carrera que dicta un instituto."""

    class Estado(models.TextChoices):
        BORRADOR = "borrador", "Borrador (sin publicar)"
        PUBLICADA = "publicada", "Publicada"
        DADA_DE_BAJA = "dada_de_baja", "Dada de baja"

    instituto = models.ForeignKey(
        Instituto, on_delete=models.CASCADE, related_name="carreras"
    )
    # Decisión 03: área, título y duración pueden faltar mientras la
    # carrera es un borrador (ej. detectada por la ingesta automática).
    # Para publicarla son obligatorios (ver CAMPOS_PARA_PUBLICAR).
    area = models.ForeignKey(
        AreaEstudio,
        on_delete=models.PROTECT,
        related_name="carreras",
        verbose_name="área de estudio",
        null=True,
        blank=True,
    )
    nombre = models.CharField(max_length=200)
    titulo = models.CharField("título", max_length=200, blank=True)
    duracion_anios = models.DecimalField(
        "duración (años)",
        max_digits=3,
        decimal_places=1,
        validators=[MinValueValidator(0)],
        null=True,
        blank=True,
    )
    requisitos = models.TextField(blank=True)
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.BORRADOR
    )
    fuente = models.ForeignKey(
        "trazabilidad.FuenteDato",
        on_delete=models.PROTECT,
        related_name="carreras",
    )
    verificado_en = models.DateTimeField(null=True, blank=True)
    sedes = models.ManyToManyField(
        Sede, through="OfertaSede", related_name="carreras"
    )

    # Campos que una carrera necesita para poder publicarse (decisión 03).
    CAMPOS_PARA_PUBLICAR = ("area", "titulo", "duracion_anios")

    class Meta:
        db_table = "carrera"
        verbose_name = "carrera"
        verbose_name_plural = "carreras"
        ordering = ["nombre"]
        constraints = [
            # Garantía en la base: nunca hay una carrera publicada sin
            # área, título o duración.
            models.CheckConstraint(
                condition=(
                    ~models.Q(estado="publicada")
                    | (
                        models.Q(area__isnull=False)
                        & models.Q(duracion_anios__isnull=False)
                        & ~models.Q(titulo="")
                    )
                ),
                name="carrera_publicada_completa",
            ),
        ]

    def __str__(self):
        return f"{self.nombre} — {self.instituto}"

    def campos_faltantes_para_publicar(self):
        """Nombres legibles de los campos que faltan para publicarla."""
        faltantes = []
        for nombre in self.CAMPOS_PARA_PUBLICAR:
            if getattr(self, nombre) in (None, ""):
                campo = self._meta.get_field(nombre)
                faltantes.append(str(campo.verbose_name))
        return faltantes

    @property
    def pendiente_de_actualizacion(self):
        """True si el dato superó el plazo de verificación (RF18)."""
        if self.verificado_en is None:
            return True
        return timezone.now() - self.verificado_en > PLAZO_VERIFICACION


class OfertaSede(models.Model):
    """En qué sede, modalidad y turnos se dicta una carrera."""

    class Modalidad(models.TextChoices):
        PRESENCIAL = "presencial", "Presencial"
        SEMIPRESENCIAL = "semipresencial", "Semipresencial"
        A_DISTANCIA = "a_distancia", "A distancia"

    carrera = models.ForeignKey(
        Carrera, on_delete=models.CASCADE, related_name="ofertas"
    )
    sede = models.ForeignKey(
        Sede, on_delete=models.CASCADE, related_name="ofertas"
    )
    modalidad = models.CharField(max_length=15, choices=Modalidad.choices)
    turnos = models.CharField(
        max_length=100,
        blank=True,
        help_text="Ej.: mañana, tarde, noche.",
    )

    class Meta:
        db_table = "oferta_sede"
        verbose_name = "oferta por sede"
        verbose_name_plural = "ofertas por sede"
        # Decisión B: id propio + unicidad del par del DER.
        constraints = [
            models.UniqueConstraint(
                fields=["carrera", "sede"],
                name="oferta_sede_carrera_sede_unica",
            ),
        ]

    def __str__(self):
        return f"{self.carrera.nombre} en {self.sede}"


class PeriodoInscripcion(models.Model):
    """Fechas de inscripción de una carrera por ciclo lectivo."""

    carrera = models.ForeignKey(
        Carrera, on_delete=models.CASCADE, related_name="periodos_inscripcion"
    )
    ciclo_lectivo = models.PositiveSmallIntegerField()
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()
    fuente = models.ForeignKey(
        "trazabilidad.FuenteDato",
        on_delete=models.PROTECT,
        related_name="periodos_inscripcion",
    )

    class Meta:
        db_table = "periodo_inscripcion"
        verbose_name = "período de inscripción"
        verbose_name_plural = "períodos de inscripción"
        ordering = ["-ciclo_lectivo", "fecha_inicio"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(fecha_fin__gte=models.F("fecha_inicio")),
                name="periodo_inscripcion_fechas_validas",
            ),
        ]

    def __str__(self):
        return f"{self.carrera.nombre} {self.ciclo_lectivo}"


class Convenio(models.Model):
    """Acuerdo con un instituto (información, captación o piloto)."""

    class Tipo(models.TextChoices):
        INFORMACION = "informacion", "Información"
        CAPTACION = "captacion", "Captación"
        PILOTO = "piloto", "Piloto (información y leads, sin costo)"

    class Estado(models.TextChoices):
        VIGENTE = "vigente", "Vigente"
        VENCIDO = "vencido", "Vencido"
        RESCINDIDO = "rescindido", "Rescindido"

    instituto = models.ForeignKey(
        Instituto, on_delete=models.CASCADE, related_name="convenios"
    )
    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    email_contacto = models.EmailField(
        help_text="Contacto designado por el instituto (recibe los leads)."
    )
    fecha_inicio = models.DateField()
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.VIGENTE
    )

    # Suscripción institucional (Sección 2.5, Fase 2). Los convenios
    # existentes, piloto incluidos, quedan en el Plan Básico sin
    # vencimiento. Los pagos con Mercado Pago están en apps.suscripciones.
    class Plan(models.TextChoices):
        BASICO = "basico", "Básico"
        PRO = "pro", "Pro"
        DESTACADO = "destacado", "Destacado"

    class EstadoSuscripcion(models.TextChoices):
        ACTIVA = "activa", "Activa"
        PENDIENTE_PAGO = "pendiente_pago", "Pendiente de pago"
        VENCIDA = "vencida", "Vencida"
        CANCELADA = "cancelada", "Cancelada"

    # db_default: el código anterior a la suscripción sigue pudiendo
    # crear convenios en la misma base.
    plan = models.CharField(
        max_length=15, choices=Plan.choices, default=Plan.BASICO,
        db_default=Plan.BASICO,
    )
    estado_suscripcion = models.CharField(
        "estado de la suscripción", max_length=20,
        choices=EstadoSuscripcion.choices, default=EstadoSuscripcion.ACTIVA,
        db_default=EstadoSuscripcion.ACTIVA,
    )
    suscripcion_inicio = models.DateField(
        "inicio del plan", null=True, blank=True
    )
    suscripcion_vence = models.DateField(
        "vencimiento / próxima renovación", null=True, blank=True,
        help_text="Vacío en el Plan Básico: no vence.",
    )
    # Cancelación programada: el plan pago sigue hasta su vencimiento y
    # ese día pasa al Básico, sin perder los días pagados.
    cancelar_al_vencer = models.BooleanField(
        "pasa al Básico al vencer", default=False, db_default=False
    )
    cancelacion_solicitada_en = models.DateTimeField(
        "cancelación pedida el", null=True, blank=True
    )

    # Tipos de convenio que habilitan el envío de leads (CU08, paso 2).
    TIPOS_CON_LEADS = (Tipo.CAPTACION, Tipo.PILOTO)

    class Meta:
        db_table = "convenio"
        verbose_name = "convenio"
        verbose_name_plural = "convenios"
        ordering = ["-fecha_inicio"]

    def __str__(self):
        return f"{self.instituto} — {self.get_tipo_display()}"

    @property
    def plan_pago(self):
        return self.plan != self.Plan.BASICO

    def plan_vigente(self, hoy=None):
        """Si el plan pago está activo y no venció (el Básico, siempre)."""
        if not self.plan_pago:
            return self.estado_suscripcion == self.EstadoSuscripcion.ACTIVA
        hoy = hoy or timezone.localdate()
        return (
            self.estado_suscripcion == self.EstadoSuscripcion.ACTIVA
            and self.suscripcion_vence is not None
            and self.suscripcion_vence >= hoy
        )
