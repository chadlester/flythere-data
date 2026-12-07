#!/usr/bin/env python3
"""Build FlyThere/Resources/airports.tsv and airport-info.tsv.

Usage:
    python3 tools/build_airports.py OA_DIR|- FAA_DIR [DTPP_METAFILE] [OUT_DIR]

    OA_DIR   folder holding OurAirports airports.csv and runways.csv; "-" downloads them
             (https://ourairports.com/data/, public domain).
    FAA_DIR  unzipped "<date>_APT_CSV.zip" from the FAA 28-day NASR subscription
             (https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/NASR_Subscription/),
             holding APT_BASE.csv, APT_RWY.csv, APT_RWY_END.csv, APT_ATT.csv and APT_RMK.csv,
             plus FRQ.csv from "<date>_FRQ_CSV.zip" (frequencies) in the same folder.
    DTPP_METAFILE  optional d-TPP index for the cycle (https://aeronav.faa.gov/d-tpp/YYNN/xml_data/
             d-tpp_Metafile.xml); writes diagrams.tsv, the airport diagram PDF for each airport.
    OUT_DIR  where to write; default FlyThere/Resources.

US airports come from the FAA: identifiers are the ones ForeFlight, the G1000 and
AirNav use (the ICAO code when the FAA assigned one, e.g. KHES, otherwise the FAA
location id, e.g. O60), plus public/private use and operating status. OurAirports
supplies the friendlier names for US airports and all non-US airports.

Kept: open airports with at least one land runway. Dropped: heliports, seaplane
bases, balloonports, gliderports, ultralight parks and closed fields.

First line: "# Data YYYY-MM-DD". Then one airport per line, tab separated:
    ident  name  lat  lon  size(L/M/S)  country  municipality  elev_ft
    longest_ft  longest_surface  longest_hard_ft  use(PU/PR/MIL or empty)

airport-info.tsv has details for FAA airports, shown on the app's airport page.
First line "# Data YYYY-MM-DD", then for each airport an A line followed by its own lines:
    A  ident  fuel  tower(ATCT/NON-ATCT)  magvar(e.g. 16E)  tpa_ft  attended  lighting  landing_fee(Y/N)
    R  runway_id  length_ft  width_ft  surface  condition  lights
    E  end_id  lat  lon  true_alignment  right_traffic(Y/N)  displaced_ft  elev_ft     (after its R)
    F  label  frequency  note
    M  remark

diagrams.tsv: "# Cycle YYNN from_date to_date", then for each airport with charts:
    ident  diagram_pdfs(comma separated, may be empty)  approaches
where approaches is "name=pdf,pdf|name=pdf|..." (instrument approach plates, in FAA order).
A chart is https://aeronav.faa.gov/d-tpp/YYNN/<pdf name>.
"""
import csv
import datetime
import io
import math
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://davidmegginson.github.io/ourairports-data/"
KEEP = {"large_airport": "L", "medium_airport": "M", "small_airport": "S"}
HARD = ("ASP", "CON", "PEM", "BIT", "TAR", "PAV", "CEM", "ASFALT", "BETON", "MAC")
WATER = ("WATER", "WAT")


def load_oa(name, src_dir):
    if src_dir:
        with open(os.path.join(src_dir, name), encoding="utf-8") as f:
            return list(csv.DictReader(f))
    with urllib.request.urlopen(BASE + name) as r:
        return list(csv.DictReader(io.TextIOWrapper(r, encoding="utf-8")))


def load_faa(name, faa_dir):
    with open(os.path.join(faa_dir, name), encoding="latin-1") as f:
        return list(csv.DictReader(f))


def surface_label(s):
    u = s.upper()
    if any(h in u for h in HARD):
        return "paved", True
    if any(k in u for k in ("TURF", "GRASS", "GRS", "SOD")):
        return "turf", False
    if any(k in u for k in ("GRAV", "GRVL", "GVL", "GRE")):
        return "gravel", False
    if any(k in u for k in ("DIRT", "EARTH", "SAND", "CLAY", "SOIL")):
        return "dirt", False
    return "", False


def add_runway(best, key, length_text, surface):
    try:
        length = int(float(length_text))
    except ValueError:
        return
    if any(w in surface.upper() for w in WATER):
        return
    label, hard = surface_label(surface)
    b = best.setdefault(key, [0, "", 0])
    if length > b[0]:
        b[0], b[1] = length, label
    if hard and length > b[2]:
        b[2] = length


def clean(s):
    return s.replace("\t", " ").replace("\n", " ").strip()


def nm(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(math.radians(lon2 - lon1))
    return 3440.065 * math.acos(max(-1.0, min(1.0, c)))


def main():
    if not 3 <= len(sys.argv) <= 5:
        sys.exit(__doc__)
    metafile = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
    out_dir = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(__file__), "..", "FlyThere", "Resources")
    oa_dir = None if sys.argv[1] == "-" else sys.argv[1]
    faa_dir = sys.argv[2]

    oa_airports = load_oa("airports.csv", oa_dir)
    oa_best = {}
    for r in load_oa("runways.csv", oa_dir):
        if r["closed"] != "1":
            add_runway(oa_best, r["airport_ref"], r["length_ft"], r["surface"])

    faa_best = {}
    for r in load_faa("APT_RWY.csv", faa_dir):
        if r["SITE_TYPE_CODE"] == "A":
            add_runway(faa_best, r["SITE_NO"], r["RWY_LEN"], r["SURFACE_TYPE_CODE"])

    # OurAirports records by every code they carry, to borrow their names.
    oa_us = {}
    for a in oa_airports:
        if a["type"] in KEEP:
            for code in {a["ident"], a["gps_code"], a["local_code"], a["icao_code"]}:
                if code:
                    oa_us.setdefault(code, []).append(a)
                    if len(code) == 4 and code.startswith("K"):  # made-up K prefix, e.g. KO60
                        oa_us.setdefault(code[1:], []).append(a)

    rows = []
    site_rows = {}
    for r in load_faa("APT_BASE.csv", faa_dir):
        if r["SITE_TYPE_CODE"] != "A" or r["ARPT_STATUS"].strip() != "O":
            continue
        longest, surf, hard = faa_best.get(r["SITE_NO"], [0, "", 0])
        if not longest:
            continue
        lid, icao = r["ARPT_ID"].strip(), r["ICAO_ID"].strip()
        lat, lon = float(r["LAT_DECIMAL"]), float(r["LONG_DECIMAL"])
        # Friendlier OurAirports name if a record with the same code is within 3 nm.
        name, size, city = r["ARPT_NAME"].title(), "S", r["CITY"].title()
        country = "US"
        candidates = [a for code in (icao, lid) if code for a in oa_us.get(code, [])]
        candidates = [a for a in candidates if nm(lat, lon, float(a["latitude_deg"]), float(a["longitude_deg"])) < 3]
        if candidates:
            a = min(candidates, key=lambda a: nm(lat, lon, float(a["latitude_deg"]), float(a["longitude_deg"])))
            name, size, city = a["name"], KEEP[a["type"]], a["municipality"] or city
            country = a["iso_country"]
        rows.append([icao or lid, clean(name), f"{lat:.6f}", f"{lon:.6f}", size, country, clean(city),
                     r["ELEV"].split(".")[0], str(longest), surf, str(hard), r["FACILITY_USE_CODE"].strip()])
        site_rows[r["SITE_NO"]] = rows[-1]
    n_us = len(rows)
    faa_ids = {row[0] for row in rows}

    for a in oa_airports:
        size = KEEP.get(a["type"])
        if not size or a["iso_country"] == "US":
            continue
        # FAA data also covers US territories (Puerto Rico, Guam, Marshall Islands...).
        if faa_ids & {a["ident"], a["gps_code"], a["local_code"], a["icao_code"]} - {""}:
            continue
        try:
            lat, lon = float(a["latitude_deg"]), float(a["longitude_deg"])
        except ValueError:
            continue
        ident = a["ident"]
        if "-" in ident:  # OurAirports placeholder such as "BR-1234"
            ident = a["icao_code"] or a["gps_code"] or a["local_code"] or ident
        longest, surf, hard = oa_best.get(a["id"], [0, "", 0])
        rows.append([clean(ident), clean(a["name"]), f"{lat:.6f}", f"{lon:.6f}", size, a["iso_country"],
                     clean(a["municipality"]), a["elevation_ft"] or "", str(longest), surf, str(hard), ""])

    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "airports.tsv")
    with open(out_path, "w", encoding="utf-8") as out:
        out.write(f"# Data {datetime.date.today().isoformat()}\n")
        for row in rows:
            out.write("\t".join(row) + "\n")
    print(f"wrote {len(rows)} airports ({n_us} US from FAA) to {os.path.normpath(out_path)}")

    info_path = os.path.join(os.path.dirname(out_path), "airport-info.tsv")
    n = write_info(faa_dir, {site: row[0] for site, row in site_rows.items()}, info_path)
    print(f"wrote details for {n} airports to {os.path.normpath(info_path)}")

    if metafile:
        lid_ident = {}
        for r in load_faa("APT_BASE.csv", faa_dir):
            if r["SITE_NO"] in site_rows:
                lid_ident[r["ARPT_ID"].strip()] = site_rows[r["SITE_NO"]][0]
        diag_path = os.path.join(out_dir, "diagrams.tsv")
        n = write_diagrams(metafile, lid_ident, diag_path)
        print(f"wrote {n} airport diagrams and approaches to {os.path.normpath(diag_path)}")


def write_diagrams(metafile, lid_ident, path):
    root = ET.parse(metafile).getroot()
    def date(text):  # "0901Z  11/26/26"
        m, d, y = text.split()[-1].split("/")
        return f"20{y}-{m}-{d}"
    apd, iap = {}, {}
    for a in root.iter("airport_name"):
        ident = lid_ident.get(a.get("apt_ident", "").strip())
        if not ident:
            continue
        for rec in a.findall("record"):
            if rec.findtext("useraction", "").strip() == "D":
                continue
            code, name, pdf = rec.findtext("chart_code"), rec.findtext("chart_name").strip(), rec.findtext("pdf_name").strip()
            if code == "APD":
                apd.setdefault(ident, []).append(pdf)
            elif code == "IAP":
                plates = iap.setdefault(ident, [])
                if ", CONT." in name and plates:      # continuation page of the previous approach
                    plates[-1][1].append(pdf)
                else:
                    plates.append([clean(name).replace("|", "/").replace("=", "-"), [pdf]])
    with open(path, "w", encoding="utf-8") as out:
        out.write(f"# Cycle {root.get('cycle')} {date(root.get('from_edate'))} {date(root.get('to_edate'))}\n")
        for ident in sorted(set(apd) | set(iap)):
            plates = "|".join(f"{n}={','.join(p)}" for n, p in iap.get(ident, []))
            out.write(f"{ident}\t{','.join(apd.get(ident, []))}\t{plates}\n")
    return len(apd)


# Frequency uses, in the order the app lists them.
FREQ_LABELS = [
    ("ATIS", ("ATIS", "D-ATIS")),
    ("Clearance", ("CD/P", "CD", "CD PRE TAXI CLNC", "CLNC DEL")),
    ("Ground", ("GND/P", "GND")),
    ("Tower", ("LCL/P", "LCL")),
    ("CTAF", ("CTAF",)),
    ("UNICOM", ("UNICOM",)),
]
SKIP_FACILITY = {"RCAG", "RCO", "FSS", "ARTCC", "NAVAID"}


def freq_label(r):
    use = r["FREQ_USE"].strip().upper()
    if r["FACILITY_TYPE"] == "ASOS_AWOS":
        return r["SERVICED_SITE_TYPE"].strip() or "AWOS"
    for label, uses in FREQ_LABELS:
        if use in uses:
            return label
    if use.endswith(" DP") or use.endswith(" STAR") or "/S" in use:
        return None
    if use.startswith(("APCH", "DEP", "CLASS B", "CLASS C", "TRSA")):
        call = r["PRIMARY_APPROACH_RADIO_CALL"].strip()
        call = call.title() if len(call) > 4 else call
        kind = "Departure" if use.startswith("DEP") else "Approach"
        return f"{call} {kind}".strip()
    return None


def freq_order(label):
    names = [l for l, _ in FREQ_LABELS]
    if label in names:
        return names.index(label)
    if label.startswith(("AWOS", "ASOS")):
        return 0.5
    return 10 + (1 if label.endswith("Departure") else 0)


def attended(rows):
    parts = []
    for r in rows:
        when = " ".join(p for p in (r["MONTH"].strip(), r["DAY"].strip()) if p and p != "ALL")
        parts.append(" ".join(p for p in (when, r["HOUR"].strip()) if p))
    return "; ".join(p for p in parts if p)


def write_info(faa_dir, ident_by_site, path):
    by_site = lambda rows: {k: [r for r in g] for k, g in _group(rows, "SITE_NO").items()}
    runways = by_site(load_faa("APT_RWY.csv", faa_dir))
    ends = {}
    for r in load_faa("APT_RWY_END.csv", faa_dir):
        ends.setdefault((r["SITE_NO"], r["RWY_ID"]), []).append(r)
    att = by_site(load_faa("APT_ATT.csv", faa_dir))
    remarks = {}
    for r in load_faa("APT_RMK.csv", faa_dir):
        if r["REF_COL_NAME"] in ("GENERAL_REMARK", "LGT_SKED", "FUEL_TYPE"):
            remarks.setdefault(r["SITE_NO"], []).append(clean(r["REMARK"]))
    lid_to_site = {}
    bases = {}
    for r in load_faa("APT_BASE.csv", faa_dir):
        if r["SITE_NO"] in ident_by_site:
            bases[r["SITE_NO"]] = r
            lid_to_site[r["ARPT_ID"].strip()] = r["SITE_NO"]
    freqs = {}
    for r in load_faa("FRQ.csv", faa_dir):
        site = lid_to_site.get(r["SERVICED_FACILITY"].strip())
        if not site or r["FACILITY_TYPE"] in SKIP_FACILITY:
            continue
        label = freq_label(r)
        freq = r["FREQ"].strip()
        try:
            if label is None or float(freq) >= 225:   # UHF (military)
                continue
        except ValueError:
            continue
        note = clean(r["SECTORIZATION"])
        f = freqs.setdefault(site, {})
        notes = f.setdefault((label, freq), [])
        if note and note not in notes:
            notes.append(note)

    with open(path, "w", encoding="utf-8") as out:
        out.write(f"# Data {datetime.date.today().isoformat()}\n")
        for site, ident in ident_by_site.items():
            b = bases[site]
            mag = b["MAG_VARN"].strip()
            out.write("\t".join(["A", ident, clean(b["FUEL_TYPES"]), b["TWR_TYPE_CODE"].strip(),
                                  mag + b["MAG_HEMIS"].strip() if mag else "", b["TPA"].strip(),
                                  attended(att.get(site, [])), clean(b["LGT_SKED"]),
                                  b["LNDG_FEE_FLAG"].strip()]) + "\n")
            for rw in runways.get(site, []):
                out.write("\t".join(["R", rw["RWY_ID"].strip(), rw["RWY_LEN"].strip(), rw["RWY_WIDTH"].strip(),
                                      clean(rw["SURFACE_TYPE_CODE"]), clean(rw["COND"]),
                                      clean(rw["RWY_LGT_CODE"])]) + "\n")
                for e in ends.get((site, rw["RWY_ID"]), []):
                    out.write("\t".join(["E", e["RWY_END_ID"].strip(), e["LAT_DECIMAL"].strip(),
                                          e["LONG_DECIMAL"].strip(), e["TRUE_ALIGNMENT"].strip(),
                                          e["RIGHT_HAND_TRAFFIC_PAT_FLAG"].strip(),
                                          e["DISPLACED_THR_LEN"].strip(),
                                          e["RWY_END_ELEV"].strip().split(".")[0]]) + "\n")
            for (label, freq), notes in sorted(freqs.get(site, {}).items(),
                                               key=lambda kv: (freq_order(kv[0][0]), kv[0][0], float(kv[0][1]))):
                out.write("\t".join(["F", label, freq, ", ".join(notes)]) + "\n")
            for m in remarks.get(site, []):
                out.write("M\t" + m + "\n")
    return len(ident_by_site)


def _group(rows, key):
    g = {}
    for r in rows:
        g.setdefault(r[key], []).append(r)
    return g


if __name__ == "__main__":
    main()
