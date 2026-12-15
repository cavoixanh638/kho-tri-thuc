"""Allow file captures without synthesizing history for older uploads."""

from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [("ingestion", "0002_protect_capture_history")]

    operations = [
        migrations.RemoveConstraint(
            model_name="captureevent", name="capture_raw_input_ck",
        ),
        migrations.AlterField(
            model_name="captureevent", name="raw_kind",
            field=models.CharField(
                choices=[("link", "Link"), ("text", "Text"), ("file", "File")],
                max_length=12,
            ),
        ),
        migrations.AddConstraint(
            model_name="captureevent",
            constraint=models.CheckConstraint(
                condition=(Q(raw_kind="link") & ~Q(original_url=""))
                | (Q(raw_kind__in=("text", "file"), original_url="") & ~Q(raw_text="")),
                name="capture_raw_input_ck",
            ),
        ),
    ]
