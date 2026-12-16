"""Run the exact screen over the declared grid and apply the frozen qualification rule."""
from __future__ import annotations

import json
from pathlib import Path
import statistics

from . import world as w

MINIMUM_GAIN = .02          # the agent's own minimum worthwhile gain
ADVANCED_TOLERANCE = .005   # at most half a percentage point more advanced disease
FUNCTION_TOLERANCE = .01    # at most one point of function lost, on the 0-100% scale
OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "world_screen" / "screen.json"


def row(world):
    _, weight = w.profiles(world)
    rules = w.simple_rules(world)
    values = dict(usual=w.solve(world, weight.sum(axis=0, keepdims=True), w.usual_care)[0],
                  if_active=rules["if_active"], unless_fell=rules["unless_fell"], no_question=rules["no_question"],
                  simple=rules["best"]["value"], optimum=w.solve(world, weight, w.best).sum(axis=0))
    values = {k: dict(zip(w.ENDPOINTS, map(float, v))) for k, v in values.items()}
    gain = {e: values["optimum"][e] - values["simple"][e] for e in w.ENDPOINTS}
    return dict(name=world.name, factors=dict(world.__dict__), values=values, gain=gain,
                simple_rule=dict(name=rules["best"]["name"], detail=rules["best"]["rule"]),
                gain_over_if_active=values["optimum"]["b24"] - values["if_active"]["b24"],
                qualifies=qualifies(gain))


def qualifies(gain):
    return bool(gain["b24"] >= MINIMUM_GAIN and gain["advanced"] <= ADVANCED_TOLERANCE
                and gain["function"] >= -FUNCTION_TOLERANCE)


def select(rows):
    """Per reporting delay, the qualifying world with the median gain and the one with the largest.

    The lower median is used for an even count and ties go to grid order, so no
    judgment enters. At most four worlds.
    """
    chosen = []
    for delay in w.LEVELS["delay"]:
        ok = sorted((r for r in rows if r["qualifies"] and r["factors"]["delay"] == delay), key=lambda r: r["gain"]["b24"])
        if ok:
            for pick in (ok[(len(ok) - 1)//2], ok[-1]):
                if pick["name"] not in chosen:
                    chosen.append(pick["name"])
    return chosen


def main():
    rows = [row(world) for world in w.grid()]
    result = dict(worlds=len(rows), qualifying=sum(r["qualifies"] for r in rows), selected=select(rows),
                  criteria=dict(gain=MINIMUM_GAIN, advanced=ADVANCED_TOLERANCE, function=FUNCTION_TOLERANCE),
                  median_gain=statistics.median(r["gain"]["b24"] for r in rows), rows=rows, clinical_release=False)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    print(result["worlds"], "worlds;", result["qualifying"], "qualify; selected", result["selected"])


if __name__ == "__main__":
    main()
