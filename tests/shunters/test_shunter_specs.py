"""Shunter specification sanity: required fields, provenance on every vehicle, physically consistent traction/braking numbers."""
import json
import pathlib

SPEC = json.loads((pathlib.Path(__file__).resolve().parents[2] / "specifications" / "shunters" / "shunters.json").read_text())


def test_every_vehicle_declares_provenance_and_no_validation_claim():
    assert SPEC["empirical_validation"] == "NOT VALIDATED"
    for v in SPEC["vehicles"]:
        assert v["provenance"].startswith("ASSUMED"), v["id"]
        for k in ("mass_t", "dimensions_m", "traction", "braking", "speed_limits_kmh", "coupling", "max_cut_t"):
            assert k in v, (v["id"], k)


def test_starting_effort_is_adhesion_limited_and_speeds_are_ordered():
    for v in SPEC["vehicles"]:
        limit = v["traction"]["adhesion_coefficient"] * v["mass_t"] * 1000 * 9.81 / 1000
        assert v["traction"]["starting_tractive_effort_kN"] <= limit * 1.02, v["id"]
        assert v["traction"]["continuous_tractive_effort_kN"] < v["traction"]["starting_tractive_effort_kN"]
        s = v["speed_limits_kmh"]
        assert s["coupling_approach"] < s["yard"] <= s["lead"]
        assert v["braking"]["service_decel_mps2_with_cut"] <= v["braking"]["service_decel_mps2_light"] < v["braking"]["emergency_decel_mps2"]
