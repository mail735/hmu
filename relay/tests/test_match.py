"""Treffer nur, wenn BEIDE frei sind (stabil, frisch, nicht pausiert)."""

import server
from conftest import auth


def _stable(clock):
    clock.advance(server.STABILITY_WINDOW_SECONDS + 1)


def test_beide_frei_und_stabil_ergibt_gemeinsamen_treffer(make_pair, signal, poll, clock):
    a, b, pair_id = make_pair()
    signal(a)
    signal(b)
    _stable(clock)
    ra, rb = poll(a), poll(b)
    assert ra["matched"] is True and rb["matched"] is True
    assert ra["pair_id"] == rb["pair_id"] == pair_id
    assert ra["room_url"] == rb["room_url"]
    assert ra["room_url"].startswith(server.ROOM_BASE + "/ks-")


def test_nur_eine_seite_frei_kein_treffer_und_kein_zustand_der_anderen(make_pair, signal, poll, clock):
    a, b, _ = make_pair()
    signal(a)
    _stable(clock)
    # Doppel-blind: B erfährt nichts über A, A nichts über B.
    assert poll(a) == {"matched": False}
    assert poll(b) == {"matched": False}


def test_andere_seite_ausdruecklich_nicht_frei(make_pair, signal, poll, clock):
    a, b, _ = make_pair()
    signal(a)
    signal(b, state="unavailable")
    _stable(clock)
    assert poll(a)["matched"] is False


def test_kein_treffer_vor_ablauf_des_stabilitaetsfensters(make_pair, signal, poll, clock):
    a, b, _ = make_pair()
    signal(a)
    signal(b)
    clock.advance(server.STABILITY_WINDOW_SECONDS - 10)
    assert poll(a)["matched"] is False
    clock.advance(20)
    assert poll(a)["matched"] is True


def test_abgelaufenes_signal_gilt_als_unbekannt_nie_als_frei(make_pair, signal, poll, clock):
    a, b, _ = make_pair()
    signal(a, ttl=3600)
    signal(b, ttl=server.GESTURE_FREE_MIN_SECONDS)  # 5 Min, kürzer geht nicht
    clock.advance(server.GESTURE_FREE_MIN_SECONDS + 1)
    r = poll(a)
    assert r["matched"] is False


def test_hoehere_quelle_nicht_frei_schlaegt_niedrigere_frei(make_pair, signal, poll, clock):
    a, b, _ = make_pair()
    signal(a)
    signal(b, source="cloud", ttl=3600)
    signal(b, source="gesture", state="unavailable")
    _stable(clock)
    assert poll(a)["matched"] is False


def test_pausierter_kontakt_ergibt_keinen_treffer(client, make_pair, signal, poll, clock):
    a, b, pair_id = make_pair()
    r = client.post(f"/contacts/{pair_id}/pause", json={"paused": True}, headers=auth(b))
    assert r.get_json()["paused"] is True
    signal(a)
    signal(b)
    _stable(clock)
    assert poll(a)["matched"] is False
    assert poll(b)["matched"] is False


def test_signal_aendert_sich_fenster_beginnt_neu(make_pair, signal, poll, clock):
    a, b, _ = make_pair()
    signal(a)
    signal(b)
    clock.advance(server.STABILITY_WINDOW_SECONDS - 60)
    signal(b, state="unavailable")
    clock.advance(30)
    signal(b)  # wieder frei: das Fenster für B zählt von vorn
    clock.advance(60)
    assert poll(a)["matched"] is False
    clock.advance(server.STABILITY_WINDOW_SECONDS)
    assert poll(a)["matched"] is True
