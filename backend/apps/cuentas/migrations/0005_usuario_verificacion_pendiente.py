from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cuentas", "0004_usuario_rango_etario"),
    ]

    operations = [
        migrations.AddField(
            model_name="usuario",
            name="verificacion_pendiente",
            field=models.BooleanField(
                db_default=False,
                default=False,
                verbose_name="correo pendiente de verificación",
            ),
        ),
    ]
