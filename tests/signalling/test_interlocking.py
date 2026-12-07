# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Interlocking and aspect logic for turnouts, a double crossover and an automatic-block line (generic rule set)."""
import pytest

from railwayassets.geometry.alignment import Alignment, AlignmentBuilder
from railwayassets.geometry.network import TrackNetwork
from signalling import ASPECT_RULES, Aspect, Interlocking, Signal, SignalSystem, cascade, occupied_edges
from signalling.system import edges_covered

SPEC = "up.no15-136-141lb"
DIV_SPEED = 11.1        # test value only (40 km/h); not a design standard


# ------------------------------------------------------------------------------------------ one turnout
def turnout_layout():
    net = TrackNetwork("one")
    net.add_edge("main", Alignment.straight(1000.0), "W", "E")
    net.insert_turnout("main", 300.0, SPEC, True)
    il = Interlocking(net)
    div = [e for e in net.edges if e.startswith("main.div")][0]
    il.define_route("R_main", [("main.a", 1), ("main.b", 1)], "S1", "S2")
    il.define_route("R_div", [("main.a", 1), (div, 1)], "S1", "S3", speed_limit=DIV_SPEED)
    sigs = [
        Signal("S1", "main.a", 1, 5.0, ("main.a", "main.b")),
        Signal("S2", "main.b", 1, 690.0, ("main.b",), controlled=False),
        Signal("S3", div, 1, 100.0, (div,), controlled=False),
    ]
    return net, il, SignalSystem(il, sigs), div


def test_route_requirements_and_conflicts():
    net, il, _, div = turnout_layout()
    assert il.routes["R_main"].positions == {"N0": "normal"} and not il.routes["R_main"].diverging
    assert il.routes["R_div"].positions == {"N0": "reverse"} and il.routes["R_div"].diverging
    table = il.conflict_table()
    assert list(table) == [("R_div", "R_main")]
    text = " ".join(table[("R_div", "R_main")])
    assert "switch N0" in text and "section main.a" in text


def test_conflicting_route_is_refused_until_the_first_is_released():
    net, il, _, _ = turnout_layout()
    assert il.request("R_main").granted and net.switches["N0"].position == "normal"
    res = il.request("R_div")
    assert not res.granted and any("conflicts with active route R_main" in r for r in res.reasons)
    assert net.switches["N0"].position == "normal"                        # a refused request moves nothing
    assert il.release("R_main").granted
    assert il.request("R_div").granted and net.switches["N0"].position == "reverse"


def test_switch_is_locked_by_a_set_route_and_by_occupancy():
    net, il, _, _ = turnout_layout()
    il.request("R_main")
    r = il.can_move_switch("N0", "reverse")
    assert not r.granted and "locked normal by route R_main" in r.reasons[0]
    assert il.can_move_switch("N0", "normal").granted                      # holding the locked position is fine
    il.release("R_main")
    assert il.can_move_switch("N0", "reverse").granted
    r = il.move_switch("N0", "reverse", occupied_edges={"main.b"})         # a train sitting at the switch
    assert not r.granted and net.switches["N0"].position == "normal"
    assert il.move_switch("N0", "reverse").granted and net.switches["N0"].position == "reverse"


def test_route_is_refused_over_an_occupied_section_and_release_waits_for_the_train():
    net, il, _, _ = turnout_layout()
    res = il.request("R_main", occupied_edges={"main.b"})
    assert not res.granted and "section main.b is occupied" in res.reasons
    assert il.request("R_main").granted
    assert not il.release("R_main", occupied_edges={"main.a"}).granted
    assert "R_main" in il.active


def test_signal_aspects_follow_route_state_and_occupancy():
    net, il, ss, div = turnout_layout()
    assert ss.aspect("S1") == Aspect.STOP                                  # R1: no route set
    il.request("R_main")
    # S2/S3 are automatic signals with no known next signal (R7): S2 shows APPROACH, S1 behind it ADVANCE_APPROACH
    assert ss.aspect("S2") == Aspect.APPROACH
    assert ss.aspect("S1") == Aspect.ADVANCE_APPROACH
    assert ss.aspect("S1", occupied={"main.b"}) == Aspect.STOP             # R4: train in the route
    assert ss.aspect("S1", occupied={"main.a"}) == Aspect.STOP
    il.release("R_main")
    il.request("R_div")
    assert ss.aspect("S1") == Aspect.RESTRICTING                           # R3: diverging route caps the aspect
    il.release("R_div")
    assert ss.aspect("S1") == Aspect.STOP


def test_diverging_route_without_a_speed_limit_never_clears():
    net, il, ss, div = turnout_layout()
    il.routes["R_div"].speed_limit = None
    il.request("R_div")
    assert ss.aspect("S1") == Aspect.STOP


# ------------------------------------------------------------------------------------------ automatic block line
def test_automatic_block_cascade():
    net = TrackNetwork("line")
    for i in range(5):
        net.add_edge(f"b{i}", Alignment.straight(1000.0), f"n{i}", f"n{i + 1}")
    il = Interlocking(net)
    sigs = [Signal(f"a{i}", f"b{i}", 1, 0.0, (f"b{i}",), controlled=False, next_signal=(f"a{i + 1}" if i < 4 else None))
            for i in range(5)]
    ss = SignalSystem(il, sigs)
    assert [ss.aspect(f"a{i}") for i in range(5)] == [Aspect.CLEAR, Aspect.CLEAR, Aspect.CLEAR, Aspect.ADVANCE_APPROACH, Aspect.APPROACH]
    occ = {"b3"}
    assert [ss.aspect(f"a{i}", occ) for i in range(5)] == [Aspect.CLEAR, Aspect.ADVANCE_APPROACH, Aspect.APPROACH, Aspect.STOP, Aspect.APPROACH]


def test_cascade_function_matches_the_documented_rule():
    assert cascade(Aspect.STOP) == Aspect.APPROACH and cascade(None) == Aspect.APPROACH
    assert cascade(Aspect.APPROACH) == Aspect.ADVANCE_APPROACH and cascade(Aspect.RESTRICTING) == Aspect.ADVANCE_APPROACH
    assert cascade(Aspect.ADVANCE_APPROACH) == Aspect.CLEAR and cascade(Aspect.CLEAR) == Aspect.CLEAR
    assert cascade(Aspect.CLEAR, diverging=True) == Aspect.RESTRICTING
    assert set(ASPECT_RULES) == {"R1", "R2", "R3", "R4", "R5", "R6", "R7"}


# ------------------------------------------------------------------------------------------ merge (trailing) conflict
def test_two_routes_merging_onto_one_track_conflict():
    net, il, _, div = turnout_layout()
    # a train from the diverging branch running back through the switch (trailing) and the main-line train both need main.a... in
    # opposite directions; and a trailing move from main.b also uses the toe edge
    il.define_route("T_div", [(div, -1), ("main.a", -1)], "S5")
    il.define_route("T_main", [("main.b", -1), ("main.a", -1)], "S6")
    assert il.routes["T_div"].positions == {"N0": "reverse"} and il.routes["T_main"].positions == {"N0": "normal"}
    assert not il.routes["T_div"].diverging                                # trailing, not a diverging (facing) move
    c = il.conflicts("T_div", "T_main")
    assert any("switch N0" in x for x in c) and any("section main.a" in x for x in c)
    c2 = il.conflicts("R_main", "T_main")                                  # opposing directions on shared sections
    assert any("opposing" in x for x in c2)


# ------------------------------------------------------------------------------------------ double crossover
def dx_layout():
    net = TrackNetwork("dx")
    net.add_edge("A", Alignment.straight(900.0), "A0", "A1")
    net.add_edge("B", AlignmentBuilder("B", y0=4.5).straight(900.0).build(), "B0", "B1")
    info = net.insert_double_crossover("A", "B", 300.0, SPEC, 4.5)
    il = Interlocking(net)
    ea, eb, dg = info["edges_a"], info["edges_b"], info["diagonals"]
    il.define_route("A_thru", [(e, 1) for e in ea], "SA")
    il.define_route("B_thru", [(e, 1) for e in eb], "SB")
    il.define_route("AB", [(ea[0], 1), (dg[0], 1), (dg[1], 1), (eb[2], 1)], "SA", speed_limit=DIV_SPEED)
    il.define_route("BA", [(eb[0], 1), (dg[2], 1), (dg[3], 1), (ea[2], 1)], "SB", speed_limit=DIV_SPEED)
    return net, il, info


def test_double_crossover_conflict_table():
    net, il, info = dx_layout()
    assert not il.conflicts("A_thru", "B_thru")                            # independent parallel moves
    assert il.conflicts("AB", "BA") and any("diamond" in x for x in il.conflicts("AB", "BA"))
    assert any("switch" in x for x in il.conflicts("A_thru", "AB"))
    assert any("section" in x for x in il.conflicts("AB", "B_thru"))        # AB runs onto B after the trailing switch
    assert il.routes["AB"].diverging and il.routes["BA"].diverging
    assert il.routes["AB"].crossings == frozenset({info["crossing"]})
    # both straight routes can be set together, but neither crossover can then be set
    assert il.request("A_thru").granted and il.request("B_thru").granted
    assert not il.request("AB").granted and not il.request("BA").granted
    il.release("A_thru"); il.release("B_thru")
    assert il.request("AB").granted
    assert not il.request("BA").granted
    assert net.switches[info["switches"][0]].position == "reverse"          # facing switch on A set for the diagonal
    assert net.switches[info["switches"][3]].position == "reverse"          # trailing switch on B set for the diagonal


# ------------------------------------------------------------------------------------------ occupancy helpers
def test_occupied_edges_from_a_route_and_train_length():
    net, il, _, div = turnout_layout()
    net.switches["N0"].set("reverse")
    r = net.trace("main.a")
    assert edges_covered(r, 150.0, 100.0) == {"main.a"}
    assert edges_covered(r, 330.0, 100.0) == {"main.a", div}
    assert edges_covered(r, 330.0, 100.0 + 400.0) == {"main.a", div}
    occ = {"main.a": {"t1"}, div: set()}
    assert occupied_edges(occ) == {"main.a"}
