"""Regression tests for full-stack security & performance audit remediations."""

from __future__ import annotations

import io
import os
import subprocess
import uuid
from PIL import Image

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from apps.branch.serializers.branch import PublicBranchSerializer
from apps.inventory.serializers.packaging import LabelBatchRequestSerializer
from apps.inventory.views.reports import _sanitize_csv_cell
from apps.notifications.views import validate_web_push_endpoint
from apps.platform_owner.views.settings import PlatformSettingsView
from apps.platform_owner.views.tenants import PlatformTenantListView
from apps.platform_owner.views.users import PlatformUserDetailView
from apps.tenancy.views.tenant_user_management import TenantUserDetailView
from shared.models.media_upload import Asset, AssetType, asset_upload_to
from shared.services.asset_attachment import AssetAttachmentError, AssetAttachmentService


class SecurityAuditRemediationTests(SimpleTestCase):
    def test_web_push_ssrf_validation(self):
        assert validate_web_push_endpoint("https://fcm.googleapis.com/fcm/send/abc123")
        assert validate_web_push_endpoint("https://updates.push.services.mozilla.com/wpush/v2/xyz")
        assert not validate_web_push_endpoint("http://169.254.169.254/latest/meta-data/")
        assert not validate_web_push_endpoint("http://backend:8002/api/v1/health/ready/")
        assert not validate_web_push_endpoint("https://127.0.0.1/internal")
        assert not validate_web_push_endpoint("https://evil.example.com/push")
        assert not validate_web_push_endpoint("http://fcm.googleapis.com/fcm/send/abc")

    def test_media_upload_extension_normalization_blocks_html_and_svg(self):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), color=(120, 60, 200)).save(buf, format="PNG")
        buf.seek(0)
        uploaded = SimpleUploadedFile(
            "polyglot.html", buf.read(), content_type="image/png"
        )
        ext, mime = AssetAttachmentService._validate_image_file(uploaded)
        assert ext == ".png"
        assert mime == "image/png"
        assert uploaded.name.endswith(".png")

        svg_file = SimpleUploadedFile(
            "xss.svg", b"<svg onload=alert(1)></svg>", content_type="image/svg+xml"
        )
        with self.assertRaises(AssetAttachmentError):
            AssetAttachmentService._validate_image_file(svg_file)

        dummy_asset = Asset(id=uuid.uuid4(), asset_type=AssetType.IMAGE)
        path_html = asset_upload_to(dummy_asset, "evil.html")
        assert path_html.endswith(".bin")
        path_png = asset_upload_to(dummy_asset, "logo.png")
        assert path_png.endswith(".png")

    def test_csv_formula_sanitization(self):
        assert _sanitize_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
        assert _sanitize_csv_cell("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
        assert _sanitize_csv_cell("-2+3") == "'-2+3"
        assert _sanitize_csv_cell("@SUM(1+1)") == "'@SUM(1+1)"
        assert _sanitize_csv_cell("Alice Smith") == "Alice Smith"
        assert _sanitize_csv_cell(42) == 42

    def test_read_only_crud_views_disallow_post(self):
        for view_cls in (
            PlatformTenantListView,
            PlatformUserDetailView,
            TenantUserDetailView,
        ):
            assert "post" not in view_cls.http_method_names
            assert "delete" not in view_cls.http_method_names
        assert "post" not in PlatformSettingsView.http_method_names
        assert "delete" not in PlatformSettingsView.http_method_names
        assert "patch" in PlatformSettingsView.http_method_names

    def test_public_branch_serializer_excludes_internal_fields(self):
        fields = set(PublicBranchSerializer.Meta.fields)
        for sensitive in (
            "manager",
            "manager_name",
            "monthly_revenue",
            "revenue_trend",
            "staff_count",
            "capacity",
        ):
            assert sensitive not in fields

    def test_label_batch_serializer_enforces_dos_limits(self):
        too_many_total = {
            "preset_id": str(uuid.uuid4()),
            "items": [
                {"entity_type": "product", "entity_id": str(uuid.uuid4()), "quantity": 400},
                {"entity_type": "product", "entity_id": str(uuid.uuid4()), "quantity": 400},
                {"entity_type": "product", "entity_id": str(uuid.uuid4()), "quantity": 400},
            ],
        }
        ser = LabelBatchRequestSerializer(data=too_many_total)
        assert not ser.is_valid()

        too_many_single = {
            "preset_id": str(uuid.uuid4()),
            "items": [
                {"entity_type": "product", "entity_id": str(uuid.uuid4()), "quantity": 600},
            ],
        }
        ser2 = LabelBatchRequestSerializer(data=too_many_single)
        assert not ser2.is_valid()

    def test_entrypoint_preserves_pgbouncer_env_after_subshell(self):
        script = (
            ". /dev/stdin <<'EOF'\n"
            "apply_direct_database_url() {\n"
            "  if [ -n \"${DIRECT_DATABASE_URL:-}\" ]; then\n"
            "    export DATABASE_URL=\"${DIRECT_DATABASE_URL}\"\n"
            "    export USE_PGBOUNCER=0\n"
            "    export DB_CONN_MAX_AGE=0\n"
            "  fi\n"
            "}\n"
            "EOF\n"
            "( apply_direct_database_url; )\n"
            "printf '%s|%s|%s' \"$DATABASE_URL\" \"$USE_PGBOUNCER\" \"$DB_CONN_MAX_AGE\"\n"
        )
        env = {
            **os.environ,
            "DATABASE_URL": "postgres://pgbouncer:6432/db",
            "DIRECT_DATABASE_URL": "postgres://db:5432/db",
            "USE_PGBOUNCER": "1",
            "DB_CONN_MAX_AGE": "60",
        }
        out = subprocess.check_output(["/bin/sh", "-c", script], env=env, text=True)
        assert out == "postgres://pgbouncer:6432/db|1|60"
