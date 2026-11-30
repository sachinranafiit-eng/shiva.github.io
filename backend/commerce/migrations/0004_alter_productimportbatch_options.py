from django.db import migrations

class Migration(migrations.Migration):
    dependencies = [('commerce', '0003_product_import_batch')]
    operations = [
        migrations.AlterModelOptions(name='productimportbatch', options={'ordering': ['-created_at']}),
    ]
