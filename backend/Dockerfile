# Backend image (Django + Celery). The same image runs the API, the Celery worker and Celery Beat;
# only the command changes (see docker-compose.yml).
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN useradd --create-home --uid 1000 appuser

# Backups (step 6a): pg_dump of the SAME major version as the database (PostgreSQL 16, from the
# PostgreSQL apt repository; Debian's own client is newer and its dumps add settings that 16 does
# not know) and xdelta3 for the differential backups.
RUN apt-get update     && apt-get install -y --no-install-recommends ca-certificates curl gnupg xdelta3     && install -d /usr/share/postgresql-common/pgdg     && curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc         -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc     && . /etc/os-release     && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt ${VERSION_CODENAME}-pgdg main"         > /etc/apt/sources.list.d/pgdg.list     && apt-get update     && apt-get install -y --no-install-recommends postgresql-client-16     && apt-get purge -y --auto-remove curl gnupg     && rm -rf /var/lib/apt/lists/*
ENV PATH="/usr/lib/postgresql/16/bin:${PATH}"
# Local backup folder (FR-01-07 as corrected); a named Docker volume is mounted here.
RUN install -d -o appuser -g appuser /backups

# --- Development target: includes test and lint tooling; code is bind-mounted by Compose --------
FROM base AS dev

COPY requirements/ requirements/
RUN pip install -r requirements/dev.txt

COPY . .

USER appuser
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

# --- Production target: runtime dependencies only, the code inside the image ---------------------
# Used by docker-compose.prod.yml (the API with Gunicorn, the Celery worker and Celery Beat).
FROM base AS prod

COPY requirements/base.txt requirements/base.txt
RUN pip install -r requirements/base.txt

COPY --chown=appuser:appuser . .

USER appuser
ENV DJANGO_SETTINGS_MODULE=config.settings.prod
EXPOSE 8000
CMD ["gunicorn", "config.wsgi"]
