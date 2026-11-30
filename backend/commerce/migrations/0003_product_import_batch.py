import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('commerce', '0002_cart_orders_wishlist_payments'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='ProductImportBatch', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('file', models.FileField(upload_to='commerce/imports/%Y/%m/')),
            ('original_filename', models.CharField(max_length=255)),
            ('status', models.CharField(choices=[('uploaded', 'Uploaded'), ('validated', 'Validated'), ('approved', 'Approved'), ('rejected', 'Rejected')], db_index=True, default='uploaded', max_length=12)),
            ('total_rows', models.PositiveIntegerField(default=0)),
            ('valid_rows', models.PositiveIntegerField(default=0)),
            ('invalid_rows', models.PositiveIntegerField(default=0)),
            ('staged_rows', models.JSONField(blank=True, default=list)),
            ('error_report', models.JSONField(blank=True, default=list)),
            ('approved_at', models.DateTimeField(blank=True, null=True)),
            ('approved_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='commerce_imports_approved', to=settings.AUTH_USER_MODEL)),
            ('created_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='commerce_import_batches', to=settings.AUTH_USER_MODEL)),
        ], options={'ordering': ['-created_at']}),
    ]
