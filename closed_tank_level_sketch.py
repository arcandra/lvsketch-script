#!/usr/bin/env python3
"""
Closed tank level sketch calculator for DP level transmitters.

Works out LRV (4 mA) and URV (20 mA), a 5-point calibration table, and a
dimensioned sketch saved as an HTML page you can open and print.

Run it:
    python closed_tank_level_sketch.py              ask me the questions
    python closed_tank_level_sketch.py --examples   run all 6 worked examples

Needs Python 3.8 or newer. No extra packages.

TUBING (ordinary DP transmitter with impulse lines)
    1  Dry leg              low side tubing filled with gas
    2  Wet leg              low side tubing filled with liquid
REMOTE SEAL / FLANGE MOUNTED
    3  Two remote seals     capillary on both nozzles, same oil
    4  Flange + capillary   transmitter on H nozzle, remote seal on L nozzle
    5  Flange + dry leg     transmitter on H nozzle, gas-filled tubing on L
    6  Flange + wet leg     transmitter on H nozzle, liquid-filled tubing on L

All elevations are VERTICAL heights in mm from one common reference (grade,
tank bottom, transmitter centerline: any, as long as it is the same for all).
DP is H side minus L side, in mmH2O: SG x height in mm.
"""

import html
import math
import re
import sys
import webbrowser
from dataclasses import dataclass
from pathlib import Path

KPA_PER_MMH2O = 0.00980665
MBAR_PER_MMH2O = 0.0980665


@dataclass
class Tank:
    tag: str
    case: int
    z_h: float            # H nozzle centerline (seal center for a remote seal)
    z_0: float            # 0% level
    z_100: float          # 100% level
    z_l: float            # L nozzle centerline = top of the L leg
    z_tx: float           # transmitter centerline
    sg: float             # tank liquid, at operating temperature
    sg_fill: float = 0.0  # wet leg liquid or capillary oil
    sg_h_tube: float = 0.0  # liquid in the H tubing (cases 1 and 2)
    sg_vapor: float = 0.0   # vapor SG relative to water, 0 = ignore


# ---------------------------------------------------------------------------
# The calculation, case by case
#
# Each function returns DP = H side - L side at a liquid level z, as a list of
# (description, SG, height in mm, sign). DP is the sum of sign x SG x height.
# Tank pressure acts on both sides, so it cancels and does not appear.
# ---------------------------------------------------------------------------

def tank_terms(t, z):
    """What the tank itself puts on the H nozzle, above the L nozzle pressure."""
    terms = [("Liquid above H nozzle", t.sg, z - t.z_h, +1)]
    if t.sg_vapor:
        terms.append(("Vapor, level to L nozzle", t.sg_vapor, t.z_l - z, +1))
    return terms


def dry_leg(t):
    """Gas-filled L tubing. Weighs nothing unless a vapor SG is given."""
    if t.sg_vapor:
        return [("Gas in dry leg", t.sg_vapor, t.z_l - t.z_tx, -1)]
    return []


def case_1(t, z):
    """Tubing, dry leg:  SG x (z - z_tx)"""
    return (tank_terms(t, z)
            + [("H tubing, nozzle to transmitter", t.sg_h_tube, t.z_h - t.z_tx, +1)]
            + dry_leg(t))


def case_2(t, z):
    """Tubing, wet leg:  SG x (z - z_tx) - SG fill x (z_l - z_tx)"""
    return (tank_terms(t, z)
            + [("H tubing, nozzle to transmitter", t.sg_h_tube, t.z_h - t.z_tx, +1),
               ("Wet leg", t.sg_fill, t.z_l - t.z_tx, -1)])


def case_3(t, z):
    """Two remote seals:  SG x (z - z_h) - SG oil x (z_l - z_h)
    The transmitter height cancels because both capillaries hold the same oil."""
    return (tank_terms(t, z)
            + [("Oil, H nozzle to L nozzle", t.sg_fill, t.z_l - t.z_h, -1)])


def case_4(t, z):
    """Flange on H, capillary on L:  SG x (z - z_h) - SG oil x (z_l - z_h)"""
    return (tank_terms(t, z)
            + [("Oil, H nozzle to L nozzle", t.sg_fill, t.z_l - t.z_h, -1)])


def case_5(t, z):
    """Flange on H, dry leg on L:  SG x (z - z_h)"""
    return tank_terms(t, z) + dry_leg(t)


def case_6(t, z):
    """Flange on H, wet leg on L:  SG x (z - z_h) - SG fill x (z_l - z_h)"""
    return (tank_terms(t, z)
            + [("Wet leg", t.sg_fill, t.z_l - t.z_h, -1)])


@dataclass
class Case:
    name: str
    terms: object
    formula: str
    h_side: str   # "tubing", "capillary" or "flange"
    l_side: str   # "dry", "wet" or "capillary"


CASES = {
    1: Case("DP transmitter with tubing, dry leg", case_1,
            "DP = SG × h", "tubing", "dry"),
    2: Case("DP transmitter with tubing, wet leg", case_2,
            "DP = SG × h − SGf × hL", "tubing", "wet"),
    3: Case("Two remote seals with capillaries", case_3,
            "DP = SG × h − SGf × D", "capillary", "capillary"),
    4: Case("Flange mounted on H, remote seal on L", case_4,
            "DP = SG × h − SGf × D", "flange", "capillary"),
    5: Case("Flange mounted on H, dry leg on L", case_5,
            "DP = SG × h", "flange", "dry"),
    6: Case("Flange mounted on H, wet leg on L", case_6,
            "DP = SG × h − SGf × D", "flange", "wet"),
}


def dp_at(t, z):
    """DP in mmH2O with the liquid at elevation z."""
    return sum(sign * sg * height for _, sg, height, sign in CASES[t.case].terms(t, z))


def calibration_table(t):
    """Rows of (level %, DP in mmH2O, mA) at 0, 25, 50, 75 and 100%."""
    return [(p, dp_at(t, t.z_0 + (t.z_100 - t.z_0) * p / 100), 4 + 0.16 * p)
            for p in (0, 25, 50, 75, 100)]


def check(t):
    """Return (errors, warnings). Errors mean the result would be meaningless."""
    errors, warnings = [], []
    if t.z_100 <= t.z_0:
        errors.append("The 100% level must be higher than the 0% level.")
    if t.z_l <= t.z_h:
        errors.append("The L nozzle must be higher than the H nozzle.")
    if t.z_0 < t.z_h:
        errors.append("The 0% level is below the H nozzle, so it can't be measured.")
    if t.z_100 > t.z_l:
        errors.append("The 100% level is above the L nozzle, so it can't be measured.")
    if t.sg <= 0:
        errors.append("The liquid SG must be more than 0.")
    if t.sg_vapor < 0 or t.sg_vapor >= t.sg:
        errors.append("The vapor SG must be 0 or more, and less than the liquid SG.")
    if CASES[t.case].l_side != "dry" and t.sg_fill <= 0:
        errors.append("The fill fluid SG must be more than 0.")
    if CASES[t.case].h_side == "tubing" and t.sg_h_tube <= 0:
        errors.append("The H tubing liquid SG must be more than 0.")

    if CASES[t.case].h_side == "tubing" and t.z_tx > t.z_h:
        warnings.append("The transmitter is above the H nozzle. On liquid service, "
                        "mount it at or below the H nozzle so gas can vent back.")
    if CASES[t.case].h_side == "capillary" and t.z_tx > t.z_h:
        warnings.append("The transmitter is above the H seal. The range is the same, "
                        "but check the maker's limits, above all if the tank can "
                        "be under vacuum.")
    if t.z_100 - t.z_0 < 100:
        warnings.append("The level range is under 100 mm. Are all heights in mm?")
    if t.sg > 3 or t.sg_fill > 3:
        warnings.append("An SG is above 3. SG is relative to water (1.0), not kg/m3.")
    return errors, warnings


# ---------------------------------------------------------------------------
# Text report
# ---------------------------------------------------------------------------

def num(value, places=1):
    """1234.50 -> '1234.5', -0.0 -> '0'."""
    text = f"{value:.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def text_report(t):
    case = CASES[t.case]
    lrv, urv = dp_at(t, t.z_0), dp_at(t, t.z_100)
    out = ["", "=" * 66, f"{t.tag}   Case {t.case}: {case.name}", "=" * 66]
    for label, z in (("LRV, 0% level, 4 mA", t.z_0), ("URV, 100% level, 20 mA", t.z_100)):
        out.append(f"\n{label}")
        for name, sg, height, sign in case.terms(t, z):
            out.append(f"  {'+' if sign > 0 else '-'} {name:<34}"
                       f"{num(sg, 4):>7} x {num(height):>7} = {sign * sg * height:>9.1f}")
        out.append(f"  {'DP':<36}{'':>17}   {dp_at(t, z):>9.1f} mmH2O")
    out += ["", f"{'Level':>6} {'mA':>6} {'mmH2O':>10} {'kPa':>9} {'mbar':>9}"]
    for p, dp, ma in calibration_table(t):
        out.append(f"{p:>5}% {ma:>6.1f} {dp:>10.1f} "
                   f"{dp * KPA_PER_MMH2O:>9.3f} {dp * MBAR_PER_MMH2O:>9.2f}")
    out += ["", f"LRV  = {lrv:.1f} mmH2O", f"URV  = {urv:.1f} mmH2O",
            f"Span = {urv - lrv:.1f} mmH2O"]
    out += [f"\nWARNING: {w}" for w in check(t)[1]]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Sketch and HTML sheet
# ---------------------------------------------------------------------------

LINE_STYLE = {  # colour, width, dash
    "liquid": ("#1f6fb2", 6, ""),
    "dry": ("#8a8f98", 6, "10 6"),
    "wet": ("#12805c", 6, ""),
    "capillary": ("#c8641b", 3, ""),
}


def sketch_svg(t):
    """Schematic drawing: heights are in the right order, but not to scale."""
    case = CASES[t.case]
    flange = case.h_side == "flange"
    z_tx = t.z_h if flange else t.z_tx

    # Spread the elevations over the drawing, with room for every label.
    levels = sorted({t.z_h, t.z_0, t.z_100, t.z_l, z_tx})
    total = (levels[-1] - levels[0]) or 1
    position, y = {}, 70.0
    for i in range(len(levels) - 1, -1, -1):
        position[levels[i]] = y
        if i:
            y += 55 + 260 * (levels[i] - levels[i - 1]) / total
    yh, y0, y100, yl, yt = (position[z] for z in (t.z_h, t.z_0, t.z_100, t.z_l, z_tx))
    top, bottom = yl - 35, yh + 35
    height = max(bottom, yt + 20) + 60

    s = []

    def line(points, color="#444", width=1.2, dash="", extra=""):
        d = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in points)
        s.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
                 f'stroke-dasharray="{dash}" stroke-linejoin="round" {extra}/>')

    def text(x, y, words, anchor="start", size=13, weight="normal", color="#1b1f24"):
        s.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" '
                 f'font-weight="{weight}" fill="{color}">{html.escape(words)}</text>')

    def dimension(x, y_a, y_b, name, value):
        if abs(y_a - y_b) > 1:
            line([(x, y_a), (x, y_b)], extra='marker-start="url(#ar)" marker-end="url(#ar)"')
            text(x + 7, (y_a + y_b) / 2 + 4, f"{name} = {num(value)}", weight="bold")
        else:
            text(x + 7, y_a - 7, f"{name} = 0", weight="bold")

    # Tank and liquid
    s.append(f'<rect x="330" y="{top:.1f}" width="190" height="{bottom - top:.1f}" rx="16" '
             'fill="#f3f4f6" stroke="#333" stroke-width="2"/>')
    s.append(f'<path d="M331,{y100:.1f} H519 V{bottom - 16:.1f} q0,15 -15,15 H346 '
             'q-15,0 -15,-15 Z" fill="#cfe4f7"/>')
    line([(331, y100), (519, y100)], "#1f6fb2", 2)
    text(425, (y0 + y100) / 2, "Liquid", "middle", 14, "bold")
    text(425, (y0 + y100) / 2 + 18, f"SG = {num(t.sg, 4)}", "middle", 14)

    # Heights on the left: from the transmitter (tubing) or the H nozzle (seals)
    tubing = case.h_side == "tubing"
    y_ref, z_ref = (yt, t.z_tx) if tubing else (yh, t.z_h)
    line([(30, y100), (330, y100)], dash="5 4")
    line([(160, y0), (519, y0)], dash="5 4")
    line([(30, y_ref), (560 if tubing else 330, y_ref)], dash="2 4")
    text(322, y100 - 7, f"100% level  EL {num(t.z_100)}", "end")
    text(322, y0 - 7, f"0% level  EL {num(t.z_0)}", "end")
    text(30, y_ref - 8 if y_ref < y100 else y_ref + 18, "Reference: " + ("transmitter centerline" if tubing else "H nozzle centerline"),
         color="#555")
    dimension(40, y100, y_ref, "h100", t.z_100 - z_ref)
    dimension(170, y0, y_ref, "h0", t.z_0 - z_ref)

    # Pipes or capillaries, from each nozzle to the transmitter box
    def leg(y_nozzle, x_drop, style):
        if abs(y_nozzle - yt) < 1:
            points = [(520, y_nozzle), (580, y_nozzle)]
        else:
            edge = yt - 20 if y_nozzle < yt else yt + 20
            points = [(520, y_nozzle), (x_drop, y_nozzle), (x_drop, edge)]
        line(points, *LINE_STYLE[style])

    leg(yl, 720, case.l_side)
    if flange:
        s.append(f'<rect x="520" y="{yh - 9:.1f}" width="60" height="18" fill="#9aa1ab"/>')
    else:
        leg(yh, 610, "liquid" if tubing else "capillary")
    for y_nozzle, kind in ((yh, case.h_side), (yl, case.l_side)):
        if kind in ("capillary", "flange"):
            s.append(f'<rect x="526" y="{y_nozzle - 15:.1f}" width="9" height="30" fill="#5b3a1e"/>')

    # Transmitter
    s.append(f'<rect x="580" y="{yt - 20:.1f}" width="170" height="40" rx="6" '
             'fill="#ffe9b8" stroke="#8a6100" stroke-width="1.5"/>')
    text(610, yt + 5, "H", "middle", 15, "bold")
    text(665, yt + 5, "DP", "middle", 13)
    text(720, yt + 5, "L", "middle", 15, "bold")
    text(682 if yl < yt < yh else 665, yt - 28 if yt < yl else yt + 38,
         f"Transmitter  EL {num(z_tx)}", "middle")

    # Nozzle labels, kept clear of the pipes
    if yt < yl:
        text(512, yl - 12, f"L nozzle  EL {num(t.z_l)}", "end")
    else:
        text(541, yl - 12, f"L nozzle  EL {num(t.z_l)}")
    if yt < yh:
        text(541, yh + 24, f"H nozzle  EL {num(t.z_h)}")
    else:
        text(512, yh + 18, f"H nozzle  EL {num(t.z_h)}", "end")

    # L leg contents and the height that counts for it
    names = {"dry": "Dry leg (gas)", "wet": "Wet leg", "capillary": "Capillary oil"}
    y_other = yt if tubing else yh
    x_label = 840 if case.l_side != "dry" else 735
    y_label = (yl + yt) / 2 if abs(yl - yt) > 1 else yl - 30
    if case.l_side == "dry":
        text(x_label, y_label, names["dry"])
    else:
        text(712, y_label, names[case.l_side], "end")
        text(712, y_label + 18, f"SGf = {num(t.sg_fill, 4)}", "end", 13, "bold")
        line([(725, yl), (800, yl)], dash="5 4")
        line([(750 if abs(y_other - yt) < 1 else 620, y_other), (800, y_other)], dash="5 4")
        dimension(790, yl, y_other, "hL" if tubing else "D", t.z_l - (t.z_tx if tubing else t.z_h))

    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 {height:.0f}" '
            'font-family="Arial, sans-serif" role="img" aria-label="Closed tank level sketch">'
            '<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" '
            'markerHeight="8" orient="auto-start-reverse"><path d="M0,1 L10,5 L0,9 Z" '
            'fill="#444"/></marker></defs>' + "".join(s) + "</svg>")


def html_sheet(t):
    case = CASES[t.case]
    lrv, urv = dp_at(t, t.z_0), dp_at(t, t.z_100)
    esc = html.escape
    terms = "".join(
        f"<tr><td>{'+' if a[3] > 0 else '−'} {esc(a[0])}</td><td>{num(a[1], 4)}</td>"
        f"<td>{num(a[2])}</td><td>{a[3] * a[1] * a[2]:.1f}</td>"
        f"<td>{num(b[2])}</td><td>{b[3] * b[1] * b[2]:.1f}</td></tr>"
        for a, b in zip(case.terms(t, t.z_0), case.terms(t, t.z_100)))
    rows = "".join(
        f"<tr><td>{p}%</td><td>{ma:.1f}</td><td>{dp:.1f}</td>"
        f"<td>{dp * KPA_PER_MMH2O:.3f}</td><td>{dp * MBAR_PER_MMH2O:.2f}</td></tr>"
        for p, dp, ma in calibration_table(t))
    warnings = "".join(f'<p class="warn">Warning: {esc(w)}</p>' for w in check(t)[1])
    extra = ""
    if case.h_side == "tubing" and t.sg_h_tube != t.sg:
        extra += f" H tubing liquid SG = {num(t.sg_h_tube, 4)}."
    if t.sg_vapor:
        extra += f" Vapor SG = {num(t.sg_vapor, 4)}."
    if extra:
        extra = "<p>The table includes corrections that the short formula leaves out:" + extra + "</p>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(t.tag)} level sketch</title><style>
body{{font:14px Arial,sans-serif;color:#1b1f24;background:#fff;max-width:920px;margin:24px auto;padding:0 16px}}
h1{{font-size:21px;margin:0}} h2{{font-size:16px;margin:20px 0 6px}} p{{margin:6px 0}}
table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #bbb;padding:5px 8px;text-align:right}}
th{{background:#f3f4f6}} th:first-child,td:first-child{{text-align:left}}
.result{{font-size:17px;font-weight:bold}} .warn{{border:2px solid #c0392b;padding:8px}} svg{{width:100%;height:auto}}
@media print{{body{{margin:0}} svg{{max-height:115mm}} table{{break-inside:avoid}}}}
</style></head><body>
<h1>{esc(t.tag)}: closed tank level sketch</h1>
<p>Case {t.case}: {esc(case.name)}. Heights in mm, not drawn to scale.</p>
{sketch_svg(t)}
<p class="result">LRV (4 mA) = {lrv:.1f} mmH₂O &nbsp; URV (20 mA) = {urv:.1f} mmH₂O &nbsp; Span = {urv - lrv:.1f} mmH₂O</p>
{warnings}
<h2>Calculation: {esc(case.formula)}</h2>
<table><tr><th>Part (SG × height)</th><th>SG</th><th>Height at 0%</th><th>mmH₂O at 0%</th><th>Height at 100%</th><th>mmH₂O at 100%</th></tr>
{terms}<tr><th>DP, H side minus L side</th><th></th><th></th><th>{lrv:.1f}</th><th></th><th>{urv:.1f}</th></tr></table>
{extra}
<h2>Calibration table</h2>
<table><tr><th>Level</th><th>mA</th><th>mmH₂O</th><th>kPa</th><th>mbar</th></tr>{rows}</table>
</body></html>"""


def save_sheet(t):
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", t.tag).strip("_") or "tank"
    path = Path(f"{name}_case{t.case}_level_sketch.html").resolve()
    copy = 2
    while path.exists():   # never overwrite an earlier sheet
        path = path.with_name(f"{name}_case{t.case}_level_sketch_{copy}.html")
        copy += 1
    path.write_text(html_sheet(t), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------

def parse_number(text, is_height):
    """Accept 0.8 or 0,8. Refuse 3,500 or 3.500 as a height: 3500 or 3.5?"""
    text = text.strip()
    if is_height and re.fullmatch(r"[+-]?\d{1,3}[.,]\d{3}", text):
        raise ValueError("Type heights in mm with no separator, for example 3500.")
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        raise ValueError("Please type a number, for example 0.8 or 3500.") from None
    if not math.isfinite(value):
        raise ValueError("Please type a normal number.")
    return value


def ask(question, default=None, is_height=False):
    while True:
        text = input(f"  {question}: ").strip()
        if not text and default is not None:
            return default
        try:
            return parse_number(text, is_height)
        except ValueError as problem:
            print(f"    {problem}")


def ask_tank():
    print("\nWhich setup do you have?")
    for number, case in CASES.items():
        if number == 1:
            print(" Tubing")
        if number == 3:
            print(" Remote seal / flange mounted")
        print(f"   {number}  {case.name}")
    choice = ""
    while choice not in [str(n) for n in CASES]:
        choice = input("Case number (1-6): ").strip()
    number = int(choice)
    case = CASES[number]
    tag = input("Tag number (for example LT-101): ").strip() or "Tank"

    print("\nElevations: vertical, in mm, all from the same reference.")
    z_h = ask("H nozzle centerline", is_height=True)
    z_0 = ask("0% level", is_height=True)
    z_100 = ask("100% level", is_height=True)
    z_l = ask("L nozzle centerline", is_height=True)
    if case.h_side == "flange":
        z_tx = z_h
    elif case.h_side == "capillary":
        z_tx = ask("Transmitter centerline (for the sketch only)", is_height=True)
    else:
        z_tx = ask("Transmitter centerline", is_height=True)

    print("\nSpecific gravity (water = 1.0):")
    sg = ask("Tank liquid SG at operating temperature")
    sg_fill = 0.0
    if case.l_side != "dry":
        sg_fill = ask("Wet leg liquid SG" if case.l_side == "wet"
                      else "Capillary oil SG (from the seal datasheet)")
    sg_h_tube = 0.0
    if case.h_side == "tubing":
        sg_h_tube = ask("H tubing liquid SG [Enter = same as tank]", default=sg)
    sg_vapor = ask("Vapor SG relative to water [Enter = 0, ignore it]", default=0.0)
    return Tank(tag, number, z_h, z_0, z_100, z_l, z_tx, sg, sg_fill, sg_h_tube, sg_vapor)


EXAMPLES = [
    # tag, case, H nozzle, 0%, 100%, L nozzle, transmitter, SG, fill SG, H tubing SG
    Tank("Example-1", 1, 500, 500, 3500, 3800, 0, 0.8, 0.0, 0.8),
    Tank("Example-2", 2, 500, 500, 3500, 3800, 0, 0.8, 1.0, 0.8),
    Tank("Example-3", 3, 500, 700, 3300, 3500, 0, 0.8, 0.93),
    Tank("Example-4", 4, 500, 700, 3300, 3500, 500, 0.8, 0.93),
    Tank("Example-5", 5, 500, 700, 3300, 3500, 500, 0.8),
    Tank("Example-6", 6, 500, 700, 3300, 3500, 500, 0.8, 1.0),
]


def main():
    if "--examples" in sys.argv[1:]:
        for t in EXAMPLES:
            print(text_report(t))
            print(f"Sheet saved: {save_sheet(t)}")
        return
    if sys.argv[1:]:
        print(__doc__)
        return
    print("CLOSED TANK LEVEL SKETCH CALCULATOR")
    while True:
        t = ask_tank()
        errors, _ = check(t)
        if errors:
            print("\nCan't calculate this tank:")
            for problem in errors:
                print(f"  - {problem}")
        else:
            print(text_report(t))
            path = save_sheet(t)
            print(f"\nSheet with sketch saved: {path}")
            webbrowser.open(path.as_uri())
        if input("\nCalculate another tank? (y/n): ").strip().lower() not in ("y", "yes"):
            return


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
