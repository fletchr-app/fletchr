"""At launch every account gets the achievements its old sessions earn, dated by those sessions (specs/design/achievements.md).
Silent by design: the app takes the first list it reads as already known and shows no hint for it."""

from django.db import migrations


def award_existing(apps, schema_editor):
    from achievements.rules import award

    Session = apps.get_model("training", "TrainingSession")
    Achievement = apps.get_model("achievements", "Achievement")
    for user_id in Session.objects.values_list("owner_id", flat=True).distinct():
        award(user_id, Session=Session, Achievement=Achievement)


class Migration(migrations.Migration):
    dependencies = [("achievements", "0001_initial")]

    operations = [migrations.RunPython(award_existing, migrations.RunPython.noop)]
