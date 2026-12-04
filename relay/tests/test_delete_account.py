"""Konto löschen (DSGVO Art. 17): DELETE /account entfernt sofort alles zu
diesem Token; die Kontakte behalten ihr eigenes Konto."""

import sqlite3

import server
from conftest import auth


def _rows_with_token(token):
    """Alle Zeilen in allen Tabellen, in denen der Token irgendwo vorkommt."""
    conn = sqlite3.connect(server.DB_PATH)
    try:
        hits = []
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        for t in tables:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]
            for row in conn.execute(f"SELECT * FROM {t}"):
                if token in [str(v) for v in row]:
                    hits.append((t, dict(zip(cols, row))))
        return hits
    finally:
        conn.close()


def test_loeschen_entfernt_alles_zum_token(client, matched_pair, signal):
    a, b, _pair_id = matched_pair
    # Noch mehr Spuren anlegen: offene Einladung, Push-Gerät, Kreis.
    assert client.post("/invites", json={}, headers=auth(a)).status_code == 200
    r = client.post("/push/subscribe", headers=auth(a), json={
        "subscription": {"endpoint": "https://push.example/abc", "keys": {"p256dh": "x", "auth": "y"}}})
    assert r.status_code == 200, r.get_json()
    r = client.post("/circles", json={"name": "Nur ich", "my_name": "A"}, headers=auth(a))
    assert r.status_code == 200
    circle_id = r.get_json()["circle"]["circle_id"]
    assert _rows_with_token(a)

    r = client.delete("/account", headers=auth(a))
    assert r.status_code == 200
    d = r.get_json()
    assert d["ok"] is True
    assert d["deleted"]["contacts"] == 1
    assert d["deleted"]["invites"] >= 2  # die verbrauchte und die offene
    assert d["deleted"]["signals"] == 1
    assert d["deleted"]["push_devices"] == 1
    assert d["deleted"]["circles"] == 1

    assert _rows_with_token(a) == []
    # Leerer Kreis verschwindet ganz.
    conn = sqlite3.connect(server.DB_PATH)
    try:
        assert conn.execute("SELECT 1 FROM circles WHERE circle_id = ?", (circle_id,)).fetchone() is None
        assert conn.execute("SELECT COUNT(*) FROM pending_matches").fetchone()[0] == 0
    finally:
        conn.close()


def test_geloeschter_token_ist_danach_unbekannt(client, make_pair):
    a, _b, _ = make_pair()
    assert client.delete("/account", headers=auth(a)).status_code == 200
    for r in (client.get("/me", headers=auth(a)),
              client.get("/poll", headers=auth(a)),
              client.delete("/account", headers=auth(a))):
        assert r.status_code == 404
        assert r.get_json()["error"] == "unknown_token"


def test_kontakt_behaelt_konto_verliert_nur_das_paar(client, matched_pair, poll):
    a, b, _ = matched_pair
    client.delete("/account", headers=auth(a))
    r = client.get("/contacts", headers=auth(b))
    assert r.status_code == 200
    assert r.get_json()["contacts"] == []
    assert poll(b) == {"matched": False}


def test_feedback_bleibt_getrennt_erhalten(client, make_pair):
    a, _b, _ = make_pair()
    assert client.post("/feedback", json={"text": "hallo"}).status_code in (200, 201)
    client.delete("/account", headers=auth(a))
    conn = sqlite3.connect(server.DB_PATH)
    try:
        assert conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0] == 1
    finally:
        conn.close()


def test_ohne_oder_mit_unbekanntem_token_wird_nichts_geloescht(client, make_pair):
    a, _b, _ = make_pair()
    assert client.delete("/account").status_code == 404
    assert client.delete("/account", headers=auth("gibt-es-nicht")).status_code == 404
    assert client.get("/me", headers=auth(a)).status_code == 200
