import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def set_existing_recipients(apps, schema_editor):
    Inquiry = apps.get_model('books', 'Inquiry')
    for inquiry in Inquiry.objects.select_related('book').iterator():
        inquiry.recipient_id = inquiry.book.owner_id
        inquiry.save(update_fields=['recipient'])


class Migration(migrations.Migration):

    dependencies = [
        ('books', '0003_userprofile'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='inquiry',
            name='requester',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='sent_inquiries',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name='inquiry',
            name='recipient',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='received_inquiries',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name='inquiry',
            name='status',
            field=models.CharField(
                choices=[
                    ('pending', 'Pending'),
                    ('accepted', 'Accepted'),
                    ('rejected', 'Rejected'),
                ],
                default='pending',
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='inquiry',
            name='response',
            field=models.TextField(blank=True, max_length=500),
        ),
        migrations.RunPython(set_existing_recipients, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='inquiry',
            name='recipient',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='received_inquiries',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
