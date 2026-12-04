from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Install pg_trgm as early as possible.

    Inventory's search-index migration (0015) creates GIN indexes using
    ``gin_trgm_ops``. Shared-app migrations run before any tenant schema is
    provisioned (both on deploy and in the test database), so installing the
    extension here guarantees it exists everywhere before those indexes are
    created. CREATE EXTENSION is idempotent and cluster-scoped.
    """

    dependencies = [
        ("shared", "0001_initial"),
    ]

    operations = [
        TrigramExtension(),
    ]
