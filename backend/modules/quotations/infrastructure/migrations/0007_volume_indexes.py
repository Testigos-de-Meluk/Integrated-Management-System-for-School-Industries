import django.contrib.postgres.indexes
import django.db.models.functions.text
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('quotations', '0006_volume'),
        # It creates the pg_trgm extension that the text indexes use.
        ("shared_kernel", "0005_text_search_index"),
        # It fills has_active_work_order. With these indexes already created, with one million
        # quotations it did not finish in 9 minutes (each changed row also changes all of them).
        ("work_orders", "0005_volume"),
    ]

    operations = [
        migrations.AddIndex(
            model_name='quotationitemmodel',
            index=django.contrib.postgres.indexes.GinIndex(django.contrib.postgres.indexes.OpClass(django.db.models.functions.text.Upper('product_code'), name='gin_trgm_ops'), django.contrib.postgres.indexes.OpClass(django.db.models.functions.text.Upper('description'), name='gin_trgm_ops'), name='quotation_item_text_idx'),
        ),
        migrations.AddIndex(
            model_name='quotationmodel',
            index=models.Index(fields=['-issued_at', '-quotation_number'], name='quotation_list_idx'),
        ),
        migrations.AddIndex(
            model_name='quotationmodel',
            index=models.Index(condition=models.Q(('has_active_work_order', False), ('status', 'APPROVED')), fields=['-approved_at', '-quotation_number'], name='quotation_available_idx'),
        ),
        migrations.AddIndex(
            model_name='quotationmodel',
            index=django.contrib.postgres.indexes.GinIndex(django.contrib.postgres.indexes.OpClass(django.db.models.functions.text.Upper('requester_full_name'), name='gin_trgm_ops'), django.contrib.postgres.indexes.OpClass(django.db.models.functions.text.Upper('requester_email'), name='gin_trgm_ops'), django.contrib.postgres.indexes.OpClass(django.db.models.functions.text.Upper('requester_phone'), name='gin_trgm_ops'), django.contrib.postgres.indexes.OpClass(django.db.models.functions.text.Upper('requester_institution'), name='gin_trgm_ops'), django.contrib.postgres.indexes.OpClass(django.db.models.functions.text.Upper('requester_tax_id'), name='gin_trgm_ops'), name='quotation_requester_text_idx'),
        ),
    ]
