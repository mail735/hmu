"""gunicorn-Einstellungen für den HMU-Relay.

Ein Prozess mit mehreren Threads: die Matching-Sperre (_lock) gilt je
Prozess, SQLite verträgt einen Schreiber. Für hunderte Paare reicht das;
mehr Prozesse erst mit einer echten Datenbank (Postgres).
"""
import os

bind = f"{os.environ.get('KS_HOST', '127.0.0.1')}:{os.environ.get('KS_PORT', '8439')}"
workers = 1
threads = int(os.environ.get("KS_THREADS", "8"))
worker_class = "gthread"
timeout = 30
graceful_timeout = 10
keepalive = 5
forwarded_allow_ips = os.environ.get("KS_FORWARDED_ALLOW_IPS", "127.0.0.1")
# Zugriffs-Log nur mit Pfad OHNE Abfrageteil (%(U)s): kein ?token= im Log.
accesslog = "-" if os.environ.get("KS_ACCESS_LOG", "1") == "1" else None
access_log_format = '%(h)s "%(m)s %(U)s" %(s)s %(B)s %(M)sms'
errorlog = "-"
# Steuer-Socket je Port (gunicorn ≥ 25): sonst teilen sich alle Instanzen
# ~/.gunicorn/gunicorn.ctl, und im Container fehlt das Home-Verzeichnis.
import tempfile as _tempfile
control_socket = os.environ.get(
    "KS_CONTROL_SOCKET",
    os.path.join(_tempfile.gettempdir(), f"hmu-gunicorn-{os.environ.get('KS_PORT', '8439')}.ctl"),
)
