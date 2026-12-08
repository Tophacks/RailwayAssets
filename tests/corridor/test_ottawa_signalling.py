# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Ottawa signal plan, route table and signal-box recorder (generic, ASSUMED plan)."""
import pytest

from corridor import engine, network, ottawa_signalling as OS, scenarios


@pytest.fixture(scope="module")
def cor():
    return network.build()


@pytest.fixture(scope="module")
def table(cor):
    return OS.route_table(cor)


def test_signal_plan(cor, table):
    sig = {s["id"]: s for s in table["signals"]}
    cp = cor.cps["OTT"]
    assert set(sig) == {"H"} | {f"D{t}" for t in range(1, len(cp.lateral) + 1)}
    assert sig["H"]["direction"] == 1 and sig["H"]["track"] == cp.approach
    first_switch = min(u0 for _, _, u0, _, _ in cp.ladder)
    assert sig["H"]["u"] < first_switch                       # home signal stands before the first switch
    last_switch = max(u1 for _, _, _, u1, _ in cp.ladder)
    for t in range(1, len(cp.lateral) + 1):
        d = sig[f"D{t}"]
        assert d["direction"] == -1 and d["u"] > last_switch   # departure signals are clear of the ladder
        assert d["u"] < min(cp.berth[(t, -1)], cp.berth[(t, 1)] - 151.3)  # ...and ahead of a standing train's west end


def test_route_table(table, cor):
    rts = {r["id"]: r for r in table["routes"]}
    n = len(cor.cps["OTT"].lateral)
    assert len(rts) == 2 * n
    assert not rts[f"H-T{n}"]["diverging"] and not rts[f"D{n}-L"]["diverging"]      # straight through on the approach track
    for t in range(1, n):
        assert rts[f"H-T{t}"]["diverging"] and rts[f"D{t}-L"]["diverging"]
        assert rts[f"H-T{t}"]["switches"] == rts[f"D{t}-L"]["switches"]               # in and out over the same crossovers
    # one approach track: every pair of routes conflicts
    for a in rts:
        assert set(table["conflicts"][a]) == set(rts) - {a}
    for a, others in table["conflicts"].items():
        for b in others:
            assert a in table["conflicts"][b]


def test_route_table_does_not_touch_live_interlocking(cor):
    before = {n: s.position for n, s in cor.net.switches.items()}
    OS.route_table(cor)
    assert {n: s.position for n, s in cor.net.switches.items()} == before
    assert not cor.il.active


def test_recorder_on_meet():
    sc = next(s for s in scenarios.all_scenarios() if s.name == "meet")
    e = engine.Engine(sc, cor=network.build())
    rec = OS.OttawaRecorder(e.cor)
    e.observers.append(rec)
    r = e.run(rec_dt=6.0)
    out = rec.result()
    assert r["completed"]
    fr = out["frames"]
    assert fr[0][0] == 0.0 and all(a[0] < b[0] for a, b in zip(fr, fr[1:]))
    n_sig = len(out["signals"])
    assert all(len(f[2]) == n_sig and len(f[1]) == len(out["switches"]) for f in fr)
    # a proceed aspect only ever appears between a "proceed" and the matching "stop" log entry
    names = [x[2] for x in out["log"]]
    assert "H-T1" in names or any(n.startswith("H-T") for n in names)
    for kind in ("proceed", "stop"):
        assert any(x[1] == kind for x in out["log"])
    for i, sid in enumerate(out["signals"]):
        for f in fr:
            if f[2][i] != "0":
                opened = [x for x in out["log"] if x[2].split("-")[0] == sid and x[0] <= f[0]]
                assert opened and opened[-1][1] == "proceed"
    # every reversed crossover was counted as switch moves
    assert sum(out["switch_moves"].values()) >= 2
