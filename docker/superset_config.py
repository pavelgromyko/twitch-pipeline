import os
from datetime import timedelta

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

# Superset runs behind a reverse proxy (Caddy) that terminates HTTPS.
ENABLE_PROXY_FIX = True

# Session cookie hardening. "Secure" is switched by an environment variable,
# because the same config is used for plain-HTTP localhost (local dev, SSH tunnel)
# and for the public HTTPS server.
SESSION_COOKIE_SECURE = os.environ.get("SUPERSET_COOKIE_SECURE", "false") == "true"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
PERMANENT_SESSION_LIFETIME = timedelta(hours=8)