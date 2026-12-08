"""Hilo de mensajes entre la persona y el instituto de cada lead.

- Nuevos estados del ciclo de vida (visto, en conversación, cerrado).
- Token único para el enlace de respuesta del instituto. Se agrega en
  tres pasos para darle a cada lead existente un valor propio.
- Modelo MensajeLead.
"""
import uuid

import django.db.models.deletion
from django.db import migrations, models


def generar_tokens(apps, schema_editor):
    Lead = apps.get_model("interacciones", "Lead")
    for lead in Lead.objects.filter(token_acceso__isnull=True).only("pk"):
        lead.token_acceso = uuid.uuid4()
        lead.save(update_fields=["token_acceso"])


class Migration(migrations.Migration):

    dependencies = [
        ("interacciones", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="lead",
            name="estado",
            field=models.CharField(
                choices=[
                    ("pendiente", "Pendiente de envío"),
                    ("enviado", "Enviado"),
                    ("visto_por_instituto", "Visto por el instituto"),
                    ("en_conversacion", "En conversación"),
                    ("cerrado", "Cerrado"),
                    ("error_envio", "Error de envío"),
                    ("revocado", "Consentimiento revocado"),
                ],
                default="pendiente",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="lead",
            name="token_acceso",
            field=models.UUIDField(
                editable=False, null=True,
                verbose_name="token de acceso del instituto",
            ),
        ),
        migrations.RunPython(generar_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="lead",
            name="token_acceso",
            field=models.UUIDField(
                default=uuid.uuid4, editable=False, unique=True,
                verbose_name="token de acceso del instituto",
            ),
        ),
        migrations.AddField(
            model_name="lead",
            name="token_vence_en",
            field=models.DateTimeField(
                blank=True, null=True,
                verbose_name="el enlace del instituto vence el",
            ),
        ),
        migrations.AddField(
            model_name="lead",
            name="visto_en",
            field=models.DateTimeField(
                blank=True, null=True,
                verbose_name="abierto por el instituto el",
            ),
        ),
        migrations.AddField(
            model_name="lead",
            name="cerrado_en",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="cerrado el"
            ),
        ),
        migrations.CreateModel(
            name="MensajeLead",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True, primary_key=True,
                        serialize=False, verbose_name="ID",
                    ),
                ),
                (
                    "remitente_tipo",
                    models.CharField(
                        choices=[
                            ("estudiante", "Estudiante"),
                            ("instituto", "Instituto"),
                        ],
                        max_length=10,
                        verbose_name="remitente",
                    ),
                ),
                ("cuerpo", models.TextField(verbose_name="mensaje")),
                (
                    "creado_en",
                    models.DateTimeField(
                        auto_now_add=True, verbose_name="enviado el"
                    ),
                ),
                (
                    "leido_en",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="leído el"
                    ),
                ),
                (
                    "lead",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="mensajes",
                        to="interacciones.lead",
                    ),
                ),
            ],
            options={
                "verbose_name": "mensaje de la consulta",
                "verbose_name_plural": "mensajes de la consulta",
                "db_table": "mensaje_lead",
                "ordering": ["creado_en", "pk"],
                "indexes": [
                    models.Index(
                        fields=["lead", "creado_en"],
                        name="mensaje_lead_hilo_idx",
                    )
                ],
            },
        ),
    ]
