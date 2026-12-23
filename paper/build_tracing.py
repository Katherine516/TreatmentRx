"""Write the advice-tracing tables and figure from the stored results. Standard library only."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "breast_patient_agent/docs/advice_tracing"
KNOWN = json.loads((DATA / "known_answer.json").read_text())
E1 = json.loads((DATA / "e1_account.json").read_text())
ELEVEN = json.loads((DATA / "eleven.json").read_text())
WORLDS = list(KNOWN["results"])  # stored in alphabetical order, so name them by their features
S1 = next(w for w in WORLDS if w.endswith("d0"))
LATE = sorted((w for w in WORLDS if w != S1), key=lambda w: KNOWN["results"][w]["twins"]["timing_agent"]["b24"]["total"])
LETTER = {w: "Late " + c for w, c in zip(LATE, "ABC")}
TIMINGS = (("blind", "None"), ("good", "Good"), ("bad", "Bad"))
ACTIONS = (("reference", "None"), ("good", "Good"), ("bad", "Bad"))


def number(x, digits=4):
    if abs(x) < 1e-10:
        return "0"
    if abs(x) < .5*10**-digits:  # too small for the table's precision: show one more digit
        digits += 1
    return "$%+.*f$" % (digits, x)


def grid(worlds):
    """Nine planted agents per world: timing skill and action skill."""
    names = [("S1" if w == S1 else LETTER[w]) for w in worlds]
    head = [r"\thead{%s%s}" % (n, k) for n in names for k in (" timing", " action")]
    lines = [r"\begin{tabular}{llrrrr}", r"\headrow",
             r"\thead{Planted timing} & \thead{Planted action} & " + " & ".join(head) + r"\\"]
    for t, tn in TIMINGS:
        for a, an in ACTIONS:
            cells = [KNOWN["results"][w]["agents"][t + "/" + a]["b24"] for w in worlds]
            lines.append(" & ".join([tn, an] + [number(c[k]) for c in cells for k in ("timing_skill", "action_skill")]) + r"\\")
    return "\n".join(lines + [r"\hline", r"\end{tabular}"]) + "\n"


def twins():
    lines = [r"\begin{tabular}{llrrrrr}", r"\headrow",
             r"\thead{World} & \thead{Planted skill} & \thead{Gain} & \thead{Offers} & \thead{Speaking} & \thead{Timing} & \thead{Action}\\"]
    for w in LATE:
        for key, name in (("timing_agent", "Timing only"), ("action_agent", "Action only")):
            t = KNOWN["results"][w]["twins"][key]
            b = t["b24"]
            lines.append(" & ".join([LETTER[w] if key == "timing_agent" else "", name, number(b["total"]),
                                     "%.2f" % t["cells"]["GL"]["offers"], number(b["speaking"]), number(b["timing_share"]),
                                     number(b["action_share"])]) + r"\\")
    return "\n".join(lines + [r"\hline", r"\end{tabular}"]) + "\n"


def figure():
    """Three waterfalls: speaking, timing and action add up to the gain. Blue is better, orange worse."""
    panels = (("value", "Benefit (0 to 1)", 1, 1., "%+.4f"), ("function", "Function (0 to 3)", 1, 1., "%+.4f"),
              ("advanced", "Advanced disease (points)", -1, 100., "%+.2f"))
    rows = (("speaking", "Speaking"), ("timing_share", "Timing"), ("action_share", "Action"), ("total", "Total"))
    out = [r"\begin{tikzpicture}[font=\footnotesize]"]
    width, gap, step = 3.3, 1.0, .62
    for r, (_, name) in enumerate(rows):
        out.append(r"\node[anchor=east] at (-.25,%.2f) {%s%s};" % (-step*r, name, " gain" if name == "Total" else ""))
    for k, (endpoint, title, better, scale, form) in enumerate(panels):
        part = {key: E1["endpoints"][endpoint][key]["mean"]*scale for key, _ in rows}
        spans, at = [], 0.
        for key in ("speaking", "timing_share", "action_share"):
            spans.append((at, at + part[key]))
            at += part[key]
        spans.append((0., part["total"]))
        low, high = min(min(s) for s in spans), max(max(s) for s in spans)
        unit, x0 = (width - 1.1)/(high - low), k*(width + gap)
        left = x0 - low*unit + (1.1 if better < 0 else 0)
        out.append(r"\node[anchor=west,font=\footnotesize\bfseries] at (%.3f,.62) {%s};" % (x0 - .1, title))
        out.append(r"\draw[cgray,line width=.6pt] (%.3f,.32) -- (%.3f,%.2f);" % (left, left, -3*step - .32))
        for r, ((key, _), (a, b)) in enumerate(zip(rows, spans)):
            y, color = -step*r, "cgray" if key == "total" else ("cblue" if better*part[key] > 0 else "corange")
            out.append(r"\fill[%s] (%.3f,%.2f) rectangle (%.3f,%.2f);" % (color, left + a*unit, y - .16, left + b*unit, y + .16))
            if r < 2:
                out.append(r"\draw[cgray,densely dotted] (%.3f,%.2f) -- (%.3f,%.2f);" % (
                    left + b*unit, y - .16, left + b*unit, y - step + .16))
            label = "$" + form % part[key] + "$"
            if better > 0:
                out.append(r"\node[anchor=west,font=\scriptsize] at (%.3f,%.2f) {%s};" % (left + max(a, b)*unit, y, label))
            else:
                out.append(r"\node[anchor=east,font=\scriptsize] at (%.3f,%.2f) {%s};" % (left + min(a, b)*unit, y, label))
    return "\n".join(out + [r"\end{tikzpicture}"]) + "\n"


ORDER = ("S1", "Late A", "Late B", "Late C")


def eleven_account():
    """The second agent: two skills with intervals, then the parts that add up."""
    lines = [r"\begin{tabular}{lrrrrrr}", r"\headrow",
             r"\thead{World} & \thead{Timing skill} & \thead{Action skill} & \thead{Gain} & \thead{Speaking} & \thead{Timing} & \thead{Action}\\"]
    for w in ORDER:
        b = ELEVEN["worlds"][w]["silent"]["b24"]
        skill = ELEVEN["primary"].get(w, b)
        cells = ["%s (%s, %s)" % tuple(number(skill[k][x]) for x in ("mean", "low", "high")) for k in ("timing_skill", "action_skill")]
        lines.append(" & ".join([w] + cells + [number(b[k]["mean"]) for k in ("total", "speaking", "timing_share", "action_share")]) + r"\\")
    return "\n".join(lines + [r"\hline", r"\end{tabular}"]) + "\n"


def eleven_silence():
    """The same fitted agent with and without silence, beside the one-line rule at every two-option visit."""
    lines = [r"\begin{tabular}{llrrrrr}", r"\headrow",
             r"\thead{World} & \thead{Advice} & \thead{Offers} & \thead{Gain} & \thead{Function} & \thead{Advanced} & \thead{Loss share}\\"]
    for w in ORDER:
        v = ELEVEN["worlds"][w]
        usual = v["silent"]["cells"]["U"]
        for name, c in (("Agent, may be silent", v["silent"]["cells"]["GL"]), ("Agent, always speaks", v["always"]["cells"]["GL"]),
                        ("One-line rule, every visit", v["always"]["cells"]["RS"])):
            lines.append(" & ".join([w if name.endswith("silent") else "", name, "%.2f" % c["offers"], number(c["b24"] - usual["b24"]),
                                     number(3*(c["function"] - usual["function"]), 3), number(100*(c["advanced"] - usual["advanced"]), 2),
                                     ("0" if c["harmed"] < 1e-12 else r"%.2f\%%" % (100*c["harmed"]))]) + r"\\")
    return "\n".join(lines + [r"\hline", r"\end{tabular}"]) + "\n"


if __name__ == "__main__":
    (HERE / "data/eleven_account.tex").write_text(eleven_account())
    (HERE / "data/eleven_silence.tex").write_text(eleven_silence())
    (HERE / "figures/account.tex").write_text(figure())
    (HERE / "data/known_main.tex").write_text(grid([S1, LATE[1]]))
    (HERE / "data/known_other.tex").write_text(grid([LATE[0], LATE[2]]))
    (HERE / "data/known_twins.tex").write_text(twins())
    print((HERE / "data/known_twins.tex").read_text())
