"""Gemeinsame Hilfen für die Relay-Tests.

- Jede Prüfung bekommt eine eigene, leere SQLite-Datei.
- Die Uhr ist eine Attrappe (`clock.advance(sekunden)`), damit Stabilitäts-
  fenster, Handschlag-Frist und Match-Lebensdauer ohne Warten prüfbar sind.
- Pushes gehen nicht raus; sie landen in `pushes` (Liste der Aufträge).

Ausführen (im Ordner relay/):
    pip install -r requirements.txt -r requirements-dev.txt
    python -m pytest
"""

import os
import sys
import tempfile
import threading
import time as _real_time

import pytest

# Vor dem Import von server.py setzen: kein Einladungs-Geheimnis, keine
# Datenbank im Projektordner, Standardwerte für Fenster und Fristen.
os.environ.pop("KS_INVITE_SECRET", None)
os.environ.pop("KS_INVITE_SECRET_FILE", None)
os.environ["KS_DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="hmu-test-"), "unused.db")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402


class FakeClock:
    """Ersetzt das Modul `time` in server.py. `sleep` blockiert für immer:
    der Hintergrund-Takt (_match_takt) bleibt so stehen und funkt den Tests
    nicht dazwischen."""

    def __init__(self, start=1_800_000_000.0):
        self.now = start

    def time(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds

    def sleep(self, _seconds):
        threading.Event().wait()

    def __getattr__(self, name):  # alles andere wie das echte Modul
        return getattr(_real_time, name)


@pytest.fixture
def clock(monkeypatch):
    c = FakeClock()
    monkeypatch.setattr(server, "time", c)
    return c


@pytest.fixture
def pushes(monkeypatch):
    sent = []
    monkeypatch.setattr(server, "_deliver_pushes_async", lambda jobs: sent.extend(jobs or []))
    return sent


@pytest.fixture
def client(tmp_path, monkeypatch, clock, pushes):
    monkeypatch.setattr(server, "DB_PATH", str(tmp_path / "relay.db"))
    server._init_db()
    server.app.config["TESTING"] = True
    with server.app.test_client() as c:
        yield c


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def make_pair(client):
    """Koppelt zwei neue Personen über Einladung + Beitritt. Gibt (a, b, pair_id)."""

    def _make():
        r = client.post("/invites", json={})
        assert r.status_code == 200, r.get_json()
        a, code = r.get_json()["token"], r.get_json()["invite_code"]
        r = client.post(f"/invites/{code}/join", json={})
        assert r.status_code == 200, r.get_json()
        return a, r.get_json()["token"], r.get_json()["pair_id"]

    return _make


@pytest.fixture
def signal(client):
    def _signal(token, state="available", source="gesture", ttl=3600, **extra):
        r = client.post("/signal", json={"source": source, "state": state, "ttl_seconds": ttl, **extra},
                        headers=auth(token))
        assert r.status_code == 200, r.get_json()
        return r.get_json()

    return _signal


@pytest.fixture
def poll(client):
    def _poll(token):
        r = client.get("/poll", headers=auth(token))
        assert r.status_code == 200, r.get_json()
        return r.get_json()

    return _poll


@pytest.fixture
def matched_pair(make_pair, signal, poll, clock):
    """Ein Paar mit frischem gemeinsamem Treffer. Gibt (a, b, pair_id)."""
    a, b, pair_id = make_pair()
    signal(a)
    signal(b)
    clock.advance(server.STABILITY_WINDOW_SECONDS + 1)
    assert poll(a)["matched"] is True
    return a, b, pair_id
