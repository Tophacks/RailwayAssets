# SPDX-License-Identifier: CC-BY-NC-SA-4.0
# Copyright (c) 2026 Tophacks - see NOTICE (attribution required; commercial use needs a licence)
"""Write specifications/stations/yards/<id>.json and register the yard sources (append-only) in references/sources.json.

Run once from the repo root: python3 scripts/generate_yard_specs.py
Facts about each yard come from the cited pages (status "sourced"); everything geometric that no source gives is
"assumed" and says so. Counts of modelled tracks are assumptions chosen to reproduce the sourced storage capacity."""
from __future__ import annotations

import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "references" / "sources.json"

STD, ART, WW, WH, WV = ("metrolinx-rmf-std-001", "metrolinx-layover-article-2025", "wikipedia-willowbrook-rmf",
                        "wikipedia-whitby-rmf", "wikipedia-via-tmc")
GRS = "wikipedia-go-rail-services"
NEW_SOURCES = {
    GRS: dict(title="GO Transit rail services (Wikipedia), section 'Train layovers'", publisher="Wikipedia (CC BY-SA 4.0)", year=2026,
              url="https://en.wikipedia.org/wiki/GO_Transit_rail_services", type="encyclopedia", accessed="2026-12-07", retrieval="raw wikitext (index.php action=raw)",
              key_facts=["Table of 14 layover facilities with address and number of trains stored (undated, partly marked 'as of September 2023')",
                         "Stouffville Yard (Old Elm GO) consists of 6 tracks and stores 6 trains",
                         "Planned: a storage facility on the Richmond Hill line south of Oriole GO near York Mills Road; a layover for five trains parallel to Lakeshore East just east of Midland Avenue"]),
    STD: dict(title="Rail Maintenance & Storage Facilities Standard MX-RMF-STD-001, Rev 00", publisher="Metrolinx", year=2023,
              url="https://assets.metrolinx.com/image/upload/v1738255786/Documents/Engineering/Rail_maintenance_and_storage_facilities_standard.pdf",
              type="owner_standard", accessed="2026-12-07", retrieval="full_text (text search)",
              key_facts=["Maximum length of a 2L + 12-car train (2 MP40 + 11 coaches + 1 cab car): 353.321 m (Table 4)",
                         "Progressive maintenance bay at least 364 m long for an L12CL train (5.9.1)",
                         "One-way service road: track centres 7.35 m; with poles/ditch 8.55 m; two-way 9.75 m; fence to track centre 5.52 m (4.2.3)",
                         "Perimeter fence at least 3.8 m from the adjacent layover track centre (4.8.1)"],
              notes="Metrolinx publications are copyrighted; only cited numeric values are recorded, the document is not redistributed."),
    ART: dict(title="Where do GO trains sleep at night?", publisher="Metrolinx", year=2025,
              url="https://www.metrolinx.com/en/discover/where-do-go-trains-sleep-at-night", type="owner_article", accessed="2026-12-07",
              retrieval="page text; the URL is the page as retrieved, re-check before relying on it",
              key_facts=["About 68 train sets stored overnight, 47 in outlying layovers; the rest at Willowbrook and Whitby",
                         "14 layover yards (some double as bus garages) and two maintenance facilities",
                         "Bathurst North and Don Yards busy on weekdays after the morning peak; Lewis Road (Hamilton) and Barrie busier overnight",
                         "Wayside power lets engines shut off while onboard systems stay powered",
                         "Heritage Road Layover under construction near Brampton: up to 12 cars, fuelling, toilet-tank servicing, light cleaning, minor maintenance; Georgetown Layover cannot store 12-car trains"]),
    WW: dict(title="Willowbrook Rail Maintenance Facility (Wikipedia)", publisher="Wikipedia (CC BY-SA 4.0)", year=2026,
             url="https://en.wikipedia.org/wiki/Willowbrook_Rail_Maintenance_Facility", type="encyclopedia", accessed="2026-12-07",
             retrieval="raw wikitext (index.php action=raw)",
             key_facts=["Opened 7 Nov 1980 (the Mimico Yard article gives 1978, the start of construction)", "Storage yard for 21 trains; 28 trains serviced per day (2021)",
                        "Diesel shop for 4-6 locomotives; coach shop with drop pit; semi-automatic wash bay; 8-day inspection bay; fuelling for up to 4 locomotives at 200 gal/min; seven buildings"]),
    WH: dict(title="Whitby Rail Maintenance Facility (Wikipedia)", publisher="Wikipedia (CC BY-SA 4.0)", year=2026,
             url="https://en.wikipedia.org/wiki/Whitby_Rail_Maintenance_Facility", type="encyclopedia", accessed="2026-12-07",
             retrieval="raw wikitext (index.php action=raw)",
             key_facts=["Capacity for 22 twelve-car trains", "13 storage bays: 2 preventative-maintenance bays + 11 canopy tracks", "11 locomotive repair bays; 12 coach repair bays",
                        "Paint shop, locomotive wash, track maintenance, train wash, wheel shop", "Over 13 miles of track; 68 switches", "Substantial completion 14 Mar 2018"]),
    WV: dict(title="Via Toronto Maintenance Centre (Wikipedia)", publisher="Wikipedia (CC BY-SA 4.0)", year=2026,
             url="https://en.wikipedia.org/wiki/Via_Toronto_Maintenance_Centre", type="encyclopedia", accessed="2026-12-07",
             retrieval="raw wikitext (index.php action=raw)",
             key_facts=["South half of the former CN Mimico Yard; main entrance 50 Drummond Street", "Opened 1985; operational turntable at the west end; wye built from an industrial spur on the east",
                        "Bisected by the Islington Avenue flyover; GO's Lakeshore West line separates it from Willowbrook"]),
}

P = lambda v, unit, status, src=(), note="": dict(value=v, unit=unit, status=status, sources=list(src), note=note)
S, A = "sourced", "assumed"
UNIT_GO = 353.321


def yard(yid, name, operator, kind, facts, functions, groups, unit, gap=5.0, per_track=2, features=None, not_modelled=(), municipality="Greater Toronto Area, ON"):
    L = per_track * unit["value"] + (per_track + 1) * gap
    return {
        "schema_version": "1", "id": yid, "name": name + " - GENERIC LAYOUT, PLANNING MODEL", "kind": "yard", "yard_kind": kind,
        "operators": [operator], "municipality": municipality, "status": "IN PROGRESS", "status_values": ["sourced", "estimated", "assumed", "blocked"],
        "status_note": "Facts about what the facility has and does come from the cited pages. The track plan is a generic ladder yard with ASSUMED track counts, spacing and lengths; "
                       "it is NOT a survey of the real yard and no photograph or map was used.",
        "recency_caveat": "Yards change (GO Expansion, VIA modernization); check dates before relying on this.",
        "facts": facts, "functions": functions,
        "layout": {
            "groups": P([[r, c] for r, c in groups], "sequence outward from the lead", A, (), "Counts per track role, in order outward from the lead (alternating south, north). Assumed unless a fact above fixes the capacity they were sized to."),
            "frog_number": P(8.0, "-", A, (), "Typical yard turnout number; not taken from a source."),
            "lead_radius": P(150.0, "m", A, (), "Diverging curve radius of each S-curve; not taken from a source."),
            "track_spacing": P(7.35, "m", S, [STD], "Centre-to-centre with a one-way service road between tracks (MX-RMF-STD-001 4.2.3 b); applied to every track here."),
            "turnout_pitch": P(45.0, "m", A, (), "Distance between successive turnouts on the lead."),
            "x_first_turnout": P(40.0, "m", A),
            "unit_length": unit,
            "unit_gap": P(gap, "m", A, (), "Gap between units and at the clearance point."),
            "units_per_track": P(per_track, "-", A, (), "Whole train units a track is sized to hold."),
            "track_length": P(round(L, 3), "m", A, (), "units_per_track x unit_length + (units_per_track+1) x gap."),
            "fence_offset": P(3.8, "m", S, [STD], "Minimum fence distance from the adjacent layover track centre (4.8.1); used for the perimeter fence."),
            "maintenance_bay_length": P(364.0, "m", S, [STD], "Minimum progressive maintenance bay length for a 12-car train (5.9.1); used for the shed length when the unit is that long."),
        },
        "service": {"dwell": {"inspection": P(1800.0, "s", A), "fuelling": P(900.0, "s", A), "wash": P(600.0, "s", A), "maintenance": P(7200.0, "s", A)},
                    "speed": P(4.0, "m/s", A, (), "Yard move speed, ~14 km/h; not from a source.")},
        "features": features or {}, "not_modelled": list(not_modelled) + ["signalling and interlocking", "crossovers and the real turnout ladder", "buildings other than generic sheds",
                                                                      "roads, parking and the exact yard outline", "grades and drainage", "overhead/wayside power equipment details"],
        "branding": "No trademarks, wordmarks or logos reproduced; blank signage only.",
    }


def fn(fid, role, text, status, srcs=(), note=""):
    return dict(id=fid, track_role=role, description=text, status=status, sources=list(srcs), note=note)


def cap_note(n):
    return f"Model capacity is sized to reach at least {n} trains; the track plan is assumed."


ws = [("inspection", 1), ("fuelling", 1), ("wash", 1), ("maintenance", 2), ("stabling", math.ceil(21 / 2))]
willow = yard("go.willowbrook-rmf", "Willowbrook Rail Maintenance Facility", "GO Transit", "maintenance",
              {"storage_capacity": P(21, "trains", S, [WW]), "trains_serviced_per_day": P(28, "trains", S, [WW], "As of 2021."),
               "fuelling_positions": P(4, "locomotives", S, [WW], "Up to four locomotives, 200 gal/min."), "diesel_shop_capacity": P("4-6", "locomotives", S, [WW]),
               "inspection_cycle": P(8, "days", S, [WW], "Regulatory inspection and preventative maintenance bay."), "buildings": P(7, "count", S, [WW]),
               "opened": P("1980-11-07", "date", S, [WW], "The Mimico Yard article gives 1978 (construction start); the Willowbrook article gives the opening."),
               "address": P("125 Judson Street, Toronto", "-", S, [WW]), "site_area": P(18600, "m2", S, [WW])},
              [fn("storage", "stabling", "Overnight storage of trains (21).", S, [WW, ART]), fn("daily-service", "inspection", "Services, cleans and fuels about 28 trains a day.", S, [WW]),
               fn("inspection", "inspection", "Regulatory inspections and preventative maintenance on an eight-day cycle.", S, [WW]),
               fn("fuelling", "fuelling", "Fuelling station for up to four locomotives.", S, [WW]), fn("washing", "wash", "Semi-automatic wash bay for tall passenger coaches.", S, [WW]),
               fn("heavy-maintenance", "maintenance", "Diesel shop (4-6 locomotives) and a coach shop with a drop pit.", S, [WW])],
              ws, P(UNIT_GO, "m", S, [STD], "Maximum length of a 2L + 12-car train."),
              not_modelled=["control centre and administration building", "the drop pit", "which of the seven buildings is which"])

wh = yard("go.whitby-rmf", "Whitby Rail Maintenance Facility", "GO Transit", "maintenance",
          {"storage_capacity": P(22, "twelve-car trains", S, [WH], "Capacity; 13 were expected at opening."), "storage_bays": P(13, "bays", S, [WH], "2 preventative-maintenance bays + 11 canopy tracks."),
           "locomotive_repair_bays": P(11, "bays", S, [WH]), "coach_repair_bays": P(12, "bays", S, [WH]), "switches": P(68, "count", S, [WH]),
           "track_length_total": P(13, "mi (over)", S, [WH]), "address": P("625 Victoria Street East, Whitby", "-", A, (), "From earlier notes; not re-verified this session."),
           "substantial_completion": P("2018-03-14", "date", S, [WH])},
          [fn("storage", "stabling", "Storage of up to 22 twelve-car trains.", S, [WH]), fn("preventative-maintenance", "inspection", "Two preventative-maintenance bays.", S, [WH]),
           fn("train-wash", "wash", "Passenger train wash and locomotive wash.", S, [WH]),
           fn("repair", "maintenance", "Locomotive repair (11 bays) and coach repair (12 bays); paint shop and wheel shop.", S, [WH])],
          [("inspection", 2), ("wash", 2), ("maintenance", 2), ("stabling", 11)], P(UNIT_GO, "m", S, [STD], "Maximum length of a 2L + 12-car train."),
          not_modelled=["paint shop, wheel shop and track-maintenance buildings as separate buildings", "the 11 + 12 individual repair bays (modelled as two shop tracks)",
                        "fuelling (not stated in the sources read)"])

via = yard("via.toronto-maintenance-centre", "VIA Rail Toronto Maintenance Centre", "VIA Rail", "maintenance",
           {"opened": P(1985, "year", S, [WV]), "address": P("50 Drummond Street, Toronto", "-", S, [WV], "Main entrance; secondary entrance on New Toronto Street at Eighth Street."),
            "site": P("south half of the former CN Mimico Yard", "-", S, [WV]), "turntable": P("operational, west end", "-", S, [WV]),
            "wye": P("built from an industrial spur on the east side", "-", S, [WV])},
           [fn("servicing", "inspection", "Stores and services VIA trains.", S, [WV]),
            fn("turning", "stabling", "A turntable (west end) and a wye (east) turn equipment.", S, [WV], "Turntable and wye are listed as features; they are not part of the ladder track roles."),
            fn("maintenance", "maintenance", "Locomotive and coach maintenance.", S, [WV], "The article calls it a locomotive and coach maintenance facility.")],
           [("inspection", 2), ("fuelling", 1), ("wash", 1), ("maintenance", 3), ("stabling", 8)],
           P(round(6 * 25.908, 3), "m", A, (), "Assumed trainset of 6 cars at 25.908 m each (the repo's Venture coach/cab car length); the real consist length is not sourced."),
           features={"turntable": dict(diameter=P(30.0, "m", A, (), "Existence sourced (Wikipedia); diameter and position assumed."), end="west")},
           not_modelled=["the wye", "Islington Avenue flyover that bisects the yard", "training complex", "wheel lathe and other shops not verified in a retrieved source"])


def layover(yid, name, trains, unit, facts, fns, extra_groups=(), notes=(), mun="Greater Toronto Area, ON", operator="GO Transit"):
    """One train per stabling track (the Stouffville Yard row gives 6 tracks / 6 trains); track count = trains stored."""
    return yard(yid, name, operator, "layover", facts, fns, [("stabling", trains)] + list(extra_groups), unit, per_track=1, not_modelled=notes, municipality=mun)


wayside = fn("wayside-power", "stabling", "Wayside power keeps onboard systems running so engines can be shut off overnight.", S, [ART], "Stated for layover yards in general; whether this yard has it is not stated.")
common_facts = {"layover_system": P(14, "layover yards", S, [ART], "System-wide count; this yard is one of them.")}
GO12 = P(UNIT_GO, "m", S, [STD], "Maximum length of a 2L + 12-car train; the length of train actually stored here is not stated.")
store = lambda trains, addr, note="": {"trains_stored": P(trains, "trains", S, [GRS], "Wikipedia layover table (undated)." + note), "address": P(addr, "-", S, [GRS])}
stor_fn = lambda: fn("storage", "stabling", "Stores trains between trips.", S, [GRS, ART])
lay = [
    layover("go.bathurst-north-yard", "Bathurst North Yard", 7, GO12, dict(common_facts, **store(7, "355 Front Street West, Toronto", " Originally CN; transferred to GO in the 1980s and opened 1987."),
            role=P("downtown layover, busy on weekdays after the morning peak", "-", S, [ART])),
            [fn("midday-storage", "stabling", "Stores trains after the morning peak, close to Union Station, ready for afternoon trips.", S, [ART]), wayside]),
    layover("go.don-yard", "Don Yard", 10, GO12, dict(common_facts, **store(10, "470 Lake Shore Boulevard East, Toronto"), role=P("downtown layover, busy on weekdays after the morning peak", "-", S, [ART])),
            [fn("midday-storage", "stabling", "Stores trains after the morning peak, close to Union Station, ready for afternoon trips.", S, [ART]), wayside]),
    layover("go.barrie-layover", "Barrie Layover (Allandale)", 6, GO12, dict(common_facts, **store(6, "24 Essa Road, Barrie", " The Wikipedia row is 'Allandale GO Station'; that it is the Metrolinx 'Barrie Layover' is an assumption."),
            role=P("outlying layover, busier overnight (Metrolinx article)", "-", S, [ART])),
            [fn("overnight-storage", "stabling", "Stores trains overnight for the morning service.", S, [ART]), wayside], mun="Barrie, ON"),
    layover("go.georgetown-layover", "Georgetown Layover", 4, P(200.0, "m", A, (), "Cannot store 12-car trains (Metrolinx article); the length of train it does hold is not stated, so a shorter unit is assumed."),
            dict(common_facts, **store(4, "55 Queen Street, Georgetown"), **{"twelve_car_storage": P(False, "-", S, [ART], "The article says Heritage Road can store 12-car trains, which Georgetown cannot.")}),
            [fn("overnight-storage", "stabling", "Stores trains on the Kitchener line; superseded in part by Heritage Road.", S, [ART]), wayside], mun="Georgetown, ON"),
    layover("go.heritage-road-layover", "Heritage Road Layover (under construction)", 4, GO12,
            dict(common_facts, **{"status": P("under construction (2025)", "-", S, [ART]), "max_cars": P(12, "cars", S, [ART])}),
            [fn("storage", "stabling", "Stores trains up to 12 cars for the Kitchener line, near Mount Pleasant GO.", S, [ART]),
             fn("fuelling", "fuelling", "Fuelling infrastructure to avoid midday trips to maintenance yards.", S, [ART]),
             fn("toilet-servicing", "stabling", "Toilet tank servicing.", S, [ART]), fn("light-cleaning", "stabling", "Light cleaning and minor maintenance.", S, [ART]), wayside],
            extra_groups=[("fuelling", 1)], mun="Brampton, ON", notes=["the real design (published only as an artist's rendering)"]),
    layover("go.bradford-layover", "Bradford Layover (temporary)", 3, GO12, dict(common_facts, **store(3, "300 Holland Street East, Bradford", " Marked temporary; an EA for a permanent facility was in progress.")),
            [stor_fn(), wayside], mun="Bradford, ON"),
    layover("go.hamilton-go-centre-layover", "Hamilton GO Centre Layover", 4, GO12, dict(common_facts, **store(4, "36 Hunter Street East, Hamilton")), [stor_fn(), wayside], mun="Hamilton, ON (outside the GTA proper)"),
    layover("go.kitchener-park-street-layover", "Kitchener (Park Street) Layover", 2, GO12, dict(common_facts, **store(2, "575 King Street West, Kitchener", " Both Kitchener yards were in use as of September 2023.")),
            [stor_fn(), wayside], mun="Kitchener, ON (outside the GTA)"),
    layover("go.kitchener-shirley-layover", "Kitchener (Shirley Avenue) Layover", 4, GO12, dict(common_facts, **store(4, "200 Shirley Avenue, Kitchener")), [stor_fn(), wayside], mun="Kitchener, ON (outside the GTA)"),
    layover("go.lewis-road-layover", "Lewis Road Layover", 4, GO12, dict(common_facts, **store(4, "Lewis Road, Hamilton"), role=P("outlying layover, busier overnight (Metrolinx article)", "-", S, [ART])),
            [fn("overnight-storage", "stabling", "Stores trains overnight for the morning service.", S, [ART]), wayside], mun="Hamilton, ON (outside the GTA proper)"),
    layover("go.stouffville-yard", "Stouffville Yard (Old Elm)", 6, GO12, dict(common_facts, **store(6, "6840 Bethesda Road, Stouffville", " The table notes the yard consists of 6 tracks.")),
            [stor_fn(), wayside], mun="Whitchurch-Stouffville, ON"),
    layover("go.milton-yard", "Milton Yard", 10, GO12, dict(common_facts, **store(10, "7374 5th Line, Milton")), [stor_fn(), wayside], mun="Milton, ON"),
    layover("go.whitby-layover-yard", "Whitby Layover Yard", 3, GO12, dict(common_facts, **store(3, "1300 Henry Street, Whitby")), [stor_fn(), wayside], mun="Whitby, ON"),
    layover("up.express-storage-track", "UP Express Storage Track", 1, P(100.0, "m", A, (), "UP Express train length is not stated in a source read; an assumed placeholder."),
            {"trains_stored": P(1, "trains", S, [GRS], "Wikipedia layover table: for use by UP Express."), "address": P("175 City View Drive, Toronto", "-", S, [GRS])},
            [fn("storage", "stabling", "Storage track for UP Express.", S, [GRS])], mun="Toronto, ON", operator="UP Express"),
    layover("go.richmond-hill-storage-planned", "Richmond Hill line storage facility (planned)", 4, GO12,
            {"status": P("planned: south of Oriole GO near York Mills Road", "-", S, [GRS], "Track count is an assumption; Wikipedia gives no size.")},
            [fn("storage", "stabling", "Planned storage facility on the Richmond Hill line.", S, [GRS])], mun="Toronto, ON", notes=["the real design (not published in a source read)"]),
    layover("go.lakeshore-east-layover-planned", "Lakeshore East layover (planned, 5 trains)", 5, GO12,
            {"status": P("planned: parallel to Lakeshore East just east of Midland Avenue", "-", S, [GRS]), "trains_planned": P(5, "trains", S, [GRS])},
            [fn("storage", "stabling", "Planned layover for five trains.", S, [GRS])], mun="Toronto, ON", notes=["the real design (not published in a source read)"]),
]
ALL = [willow, wh, via] + lay


def main():
    d = json.loads(SRC.read_text())
    txt = SRC.read_text()
    add = {k: v for k, v in NEW_SOURCES.items() if k not in d["sources"]}
    if add:
        block = "".join(",\n    " + json.dumps(k) + ": " + json.dumps(v, indent=2).replace("\n", "\n    ") for k, v in add.items())
        assert txt.endswith("\n  }\n}") or txt.endswith("\n  }\n}\n")
        i = txt.rstrip().rfind("\n  }\n}")
        SRC.write_text(txt[:i] + block + txt[i:])
    for y in ALL:
        (REPO / "specifications" / "stations" / "yards" / f"{y['id']}.json").write_text(json.dumps(y, indent=1) + "\n")
    print("wrote", len(ALL), "yard specs;", len(add), "sources added")


if __name__ == "__main__":
    main()
