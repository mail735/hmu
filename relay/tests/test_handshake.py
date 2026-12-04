"""Handschlag: Der Raum öffnet sich erst, wenn BEIDE innerhalb der Frist
(READY_WAIT_SECONDS) „Jetzt verbinden“ getippt haben."""

import server
from conftest import auth


def _ready(client, token, pair_id):
    return client.post(f"/matches/{pair_id}/ready", json={}, headers=auth(token))


def test_vor_dem_tipp_geht_nichts_auf(matched_pair, poll):
    a, _b, _ = matched_pair
    r = poll(a)
    assert r["go"] is False and r["self_ready"] is False and r["other_ready"] is False


def test_erster_tipp_wartet_ohne_raum_und_weckt_die_andere_seite(client, matched_pair, pushes, clock):
    a, b, pair_id = matched_pair
    pushes.clear()
    r = _ready(client, a, pair_id)
    assert r.status_code == 200
    d = r.get_json()
    assert d["state"] == "waiting"
    assert d["room_url"] is None
    assert d["self_ready"] is True and d["other_ready"] is False and d["go"] is False
    assert d["wait_until"] == clock.time() + server.READY_WAIT_SECONDS
    assert [(j[0], j[4]) for j in pushes] == [(b, "waiting")]


def test_zweiter_tipp_in_der_frist_oeffnet_fuer_beide(client, matched_pair, pushes, poll, clock):
    a, b, pair_id = matched_pair
    _ready(client, a, pair_id)
    clock.advance(server.READY_WAIT_SECONDS - 1)
    pushes.clear()
    d = _ready(client, b, pair_id).get_json()
    assert d["state"] == "go"
    assert d["room_url"]
    assert [(j[0], j[4]) for j in pushes] == [(a, "go")]
    ra = poll(a)
    assert ra["go"] is True and ra["room_url"] == d["room_url"]


def test_tipp_nach_ablauf_der_frist_zaehlt_nicht_mehr(client, matched_pair, poll, clock):
    a, b, pair_id = matched_pair
    _ready(client, a, pair_id)
    clock.advance(server.READY_WAIT_SECONDS + 1)
    # A's Tipp ist still verfallen: B sieht niemanden warten, B's Tipp wartet.
    assert poll(b)["other_ready"] is False
    d = _ready(client, b, pair_id).get_json()
    assert d["state"] == "waiting"
    assert d["room_url"] is None


def test_zuruecknehmen_loescht_den_eigenen_tipp(client, matched_pair):
    a, b, pair_id = matched_pair
    _ready(client, a, pair_id)
    r = client.post(f"/matches/{pair_id}/cancel", json={}, headers=auth(a))
    assert r.get_json() == {"ok": True}
    assert _ready(client, b, pair_id).get_json()["state"] == "waiting"


def test_doppelter_tipp_weckt_die_andere_seite_nur_einmal(client, matched_pair, pushes):
    a, _b, pair_id = matched_pair
    pushes.clear()
    _ready(client, a, pair_id)
    _ready(client, a, pair_id)
    assert len(pushes) == 1


def test_nach_ablauf_des_treffers_kein_handschlag_mehr(client, matched_pair, clock):
    a, _b, pair_id = matched_pair
    clock.advance(server.MATCH_TTL_SECONDS + 1)
    r = _ready(client, a, pair_id)
    assert r.status_code == 409
    assert r.get_json()["error"] == "no_active_match"


def test_fremde_person_darf_nicht_tippen(client, matched_pair, make_pair):
    _a, _b, pair_id = matched_pair
    fremd, _x, _y = make_pair()
    r = _ready(client, fremd, pair_id)
    assert r.status_code == 403
    assert r.get_json()["error"] == "not_in_pair"


def test_unbekannter_token_darf_nicht_tippen(client, matched_pair):
    _a, _b, pair_id = matched_pair
    r = _ready(client, "gibt-es-nicht", pair_id)
    assert r.status_code == 404
