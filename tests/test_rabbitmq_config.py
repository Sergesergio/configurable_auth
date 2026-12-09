from importlib.metadata import version
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def services(name):
    return yaml.safe_load((ROOT / name).read_text())["services"]


def env_value(service, key):
    environment = service.get("environment") or {}
    if isinstance(environment, list):
        for entry in environment:
            if entry.startswith(f"{key}="):
                return entry.split("=", 1)[1]
        return ""
    return str(environment.get(key, ""))


def test_the_development_stack_runs_rabbitmq_and_points_celery_at_it():
    stack = services("compose.yaml")

    assert stack["rabbitmq"]["healthcheck"] and stack["rabbitmq"]["hostname"] == "rabbitmq"
    assert ":latest" not in stack["rabbitmq"]["image"]
    for name in ("web", "worker", "beat"):
        if name in stack:
            assert env_value(stack[name], "CELERY_BROKER_URL").startswith("amqp://"), name
            assert "rabbitmq" in stack[name]["depends_on"], name


def test_the_production_stack_runs_rabbitmq_privately_and_builds_the_broker_address_from_secrets():
    stack = services("compose.prod.yaml")

    assert "ports" not in stack["rabbitmq"]
    assert (
        stack["rabbitmq"]["image"].startswith("rabbitmq:4.")
        and ":latest" not in stack["rabbitmq"]["image"]
    )
    assert stack["rabbitmq"]["hostname"] == "rabbitmq"
    for name in ("web", "worker", "beat"):
        url = env_value(stack[name], "CELERY_BROKER_URL")
        assert url.startswith("amqp://${RABBITMQ_USER") and "RABBITMQ_PASSWORD" in url, name
        assert "rabbitmq" in stack[name]["depends_on"], name


def test_kombu_is_new_enough_for_rabbitmq_4_3_and_later():
    major, minor = (int(part) for part in version("kombu").split(".")[:2])

    assert (major, minor) >= (5, 7)


def test_the_environment_examples_document_the_rabbitmq_settings():
    for name in (".env.example", ".env.prod.example"):
        text = (ROOT / name).read_text()
        assert "RABBITMQ_PASSWORD" in text and "RABBITMQ_USER" in text, name
