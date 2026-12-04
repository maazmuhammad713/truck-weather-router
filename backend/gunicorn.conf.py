"""Gunicorn settings, overridable through the environment.

Requests spend most of their time waiting on upstream providers, so concurrency comes from
threads; a planning request can take tens of seconds when the forecast cache is cold. One
process by default, because the default cache lives in process memory: with several workers
each keeps its own copy, and a request is fast or slow depending on which worker it reaches.
Run more workers only alongside a shared cache (`CACHE_URL`).
"""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
threads = int(os.environ.get("GUNICORN_THREADS", "8"))
worker_class = "gthread"
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "90"))
graceful_timeout = 30
keepalive = 5
# Recycle workers now and then so slow memory growth can't accumulate.
max_requests = 1000
max_requests_jitter = 100
accesslog = "-"
errorlog = "-"
forwarded_allow_ips = "*"
