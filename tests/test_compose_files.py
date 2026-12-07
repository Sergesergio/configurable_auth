from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def services():
    return yaml.safe_load((ROOT / "compose.prod.yaml").read_text())["services"]


def test_every_production_service_rotates_logs_limits_resources_and_restarts():
    for name, service in services().items():
        assert service["logging"]["options"]["max-size"], name
        assert service["deploy"]["resources"]["limits"]["memory"], name
        assert service["restart"] == "unless-stopped", name


def test_only_the_proxy_is_published_to_the_host():
    for name, service in services().items():
        if name != "caddy":
            assert "ports" not in service, name
    assert len(services()["caddy"]["ports"]) == 2


def test_backups_have_their_own_volume_and_working_scripts():
    backup = services()["backup"]

    assert "backups:/backups" in backup["volumes"]
    script = (ROOT / "infrastructure/backup/backup.sh").read_text()
    assert "pg_dump" in script and "BACKUP_RETENTION_DAYS" in script
    assert "pg_restore" in (ROOT / "infrastructure/backup/restore.sh").read_text()
