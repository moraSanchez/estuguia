"""Las respuestas se publican al instante; el equipo solo revisa denuncias.

Además publica las respuestas que quedaron en moderación sin ninguna
denuncia sin revisar (las de antes de este cambio), así el panel solo
muestra lo denunciado. Las que están en moderación por haber llegado al
umbral de denuncias no se tocan.
"""
from django.db import migrations, models


def publicar_pendientes_sin_denuncias(apps, schema_editor):
    Respuesta = apps.get_model("comunidad", "Respuesta")
    DenunciaRespuesta = apps.get_model("comunidad", "DenunciaRespuesta")
    denunciadas = DenunciaRespuesta.objects.filter(
        revisada=False
    ).values("respuesta_id")
    Respuesta.objects.filter(estado="pendiente").exclude(
        pk__in=denunciadas
    ).update(estado="publicada")


class Migration(migrations.Migration):

    dependencies = [
        ("comunidad", "0005_denunciarespuesta"),
    ]

    operations = [
        migrations.AlterField(
            model_name="respuesta",
            name="estado",
            field=models.CharField(
                choices=[
                    ("pendiente", "En moderación"),
                    ("publicada", "Publicada"),
                    ("rechazada", "Rechazada"),
                ],
                default="publicada",
                max_length=10,
            ),
        ),
        # Irreversible en los datos: al volver atrás, siguen publicadas.
        migrations.RunPython(
            publicar_pendientes_sin_denuncias, migrations.RunPython.noop
        ),
    ]
