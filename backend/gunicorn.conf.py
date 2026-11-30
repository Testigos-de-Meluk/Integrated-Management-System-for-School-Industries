"""Gunicorn: the server of the API outside development (``gunicorn config.wsgi``).

``runserver`` is only for development. Threads instead of only processes because some requests
mostly wait (up to ``LLM_TIMEOUT_SECONDS`` for the AI): one of them must not block the others.
Measured in phase 5 (``load/README.md``).
"""

import os

bind = "0.0.0.0:8000"
worker_class = "gthread"
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
threads = int(os.environ.get("GUNICORN_THREADS", "32"))

# Longer than the slowest normal request; a blocked worker is replaced after this time.
timeout = 60
graceful_timeout = 30
keepalive = 5

# No "max_requests" (renewing the workers): with it, every worker reached the limit at almost the
# same time and IMSI stopped answering while they started again.

# In memory: on a slow disk the health file of the workers can block them.
worker_tmp_dir = "/dev/shm"  # nosec B108 (private to the container)

errorlog = "-"
# nginx already has the access log, and here it could include data of the URLs.
accesslog = None
