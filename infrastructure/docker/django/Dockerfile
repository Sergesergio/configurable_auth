FROM python:3.15-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app

WORKDIR /app

RUN pip install --upgrade pip

RUN groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --create-home app


FROM base AS development

# Install dependencies from pyproject.toml in their own layer, so editing
# source code does not trigger a reinstall.
COPY pyproject.toml ./
RUN python -c "import tomllib; d = tomllib.load(open('pyproject.toml', 'rb'))['project']; print('\n'.join(d['dependencies'] + d['optional-dependencies']['dev']))" > /tmp/requirements-dev.txt \
    && pip install -r /tmp/requirements-dev.txt

COPY --chown=app:app . .

USER app
EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]


FROM base AS production

ENV DJANGO_SETTINGS_MODULE=config.settings.production \
    WEB_CONCURRENCY=3

COPY pyproject.toml ./
RUN python -c "import tomllib; d = tomllib.load(open('pyproject.toml', 'rb'))['project']; print('\n'.join(d['dependencies']))" > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt

COPY --chown=app:app manage.py ./
COPY --chown=app:app config ./config
COPY --chown=app:app apps ./apps

RUN mkdir -p /app/staticfiles && chown app:app /app/staticfiles

USER app

RUN DJANGO_SECRET_KEY=build-only DJANGO_ALLOWED_HOSTS=build-only OTP_HMAC_KEY=build-only API_KEY_HMAC_KEY=build-only JWT_PRIVATE_KEY_B64=YnVpbGQtb25seQ== \
    python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--access-logfile", "-", "--error-logfile", "-"]
