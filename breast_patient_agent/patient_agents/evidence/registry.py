"""Flatten ClinicalTrials.gov posted results into aggregate tables.

The v2 API nests results as measure -> class -> category -> per-arm
measurement. Calibration needs each number with its arm, its interval or
spread, and its denominator, so a target can be cited exactly; `value` and
`events` fetch one and fail loudly when a lookup is ambiguous. Nothing is
recomputed: every value is the registry's own string, converted to a float only
when it parses as one.
"""
from __future__ import annotations


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _denominators(block):
    """Group id -> count, from the first denominator of a measure or class."""
    for denom in block.get("denoms", []):
        return {count["groupId"]: number(count["value"]) for count in denom["counts"]}
    return {}


def outcomes(study):
    """One record per measure, holding one row per (class, category, arm)."""
    measures = []
    for measure in study["resultsSection"]["outcomeMeasuresModule"]["outcomeMeasures"]:
        arms = {group["id"]: group["title"] for group in measure["groups"]}
        overall = _denominators(measure)
        rows = []
        for klass in measure.get("classes", []):
            counts = _denominators(klass) or overall
            for category in klass["categories"]:
                for value in category["measurements"]:
                    rows.append({
                        "class": klass.get("title"), "category": category.get("title"),
                        "arm": arms.get(value["groupId"], value["groupId"]),
                        "value": number(value.get("value")), "spread": number(value.get("spread")),
                        "lower": number(value.get("lowerLimit")), "upper": number(value.get("upperLimit")),
                        "n": counts.get(value["groupId"]),
                    })
        measures.append({
            "measure": measure["title"], "type": measure["type"],
            "time_frame": measure.get("timeFrame", ""), "parameter": measure.get("paramType"),
            "unit": measure.get("unitOfMeasure"), "dispersion": measure.get("dispersionType"),
            "population": measure.get("populationDescription", ""),
            "analyses": [{
                "groups": [arms.get(g, g) for g in analysis.get("groupIds", [])],
                "parameter": analysis.get("paramType"), "value": number(analysis.get("paramValue")),
                "lower": number(analysis.get("ciLowerLimit")), "upper": number(analysis.get("ciUpperLimit")),
                "ci_percent": number(analysis.get("ciPctValue")),
                "method": analysis.get("statisticalMethod"), "p_value": analysis.get("pValue"),
            } for analysis in measure.get("analyses", [])],
            "rows": rows,
        })
    return measures


def adverse_events(study):
    """One row per (event term, seriousness, arm), with arms that have no one at risk dropped."""
    module = study["resultsSection"]["adverseEventsModule"]
    arms = {group["id"]: group["title"] for group in module["eventGroups"]}
    rows = []
    for serious, key in ((True, "seriousEvents"), (False, "otherEvents")):
        for event in module.get(key, []):
            for stat in event["stats"]:
                at_risk = stat.get("numAtRisk") or 0
                if not at_risk:
                    continue
                affected = stat.get("numAffected") or 0
                rows.append({
                    "term": event["term"], "organ_system": event.get("organSystem"),
                    "serious": serious, "arm": arms[stat["groupId"]],
                    "affected": affected, "at_risk": at_risk, "proportion": affected / at_risk,
                })
    return rows


def flow(study):
    """Participant-flow milestones and reasons for not completing, per arm."""
    module = study["resultsSection"]["participantFlowModule"]
    arms = {group["id"]: group["title"] for group in module["groups"]}
    rows = []
    for period in module["periods"]:
        for milestone in period["milestones"]:
            for item in milestone["achievements"]:
                rows.append({"kind": "milestone", "label": milestone["type"],
                             "arm": arms[item["groupId"]], "count": number(item.get("numSubjects"))})
        for drop in period.get("dropWithdraws", []):
            for item in drop["reasons"]:
                rows.append({"kind": "not completed", "label": drop["type"],
                             "arm": arms[item["groupId"]], "count": number(item.get("numSubjects"))})
    return rows


def summary(study, source):
    identification = study["protocolSection"]["identificationModule"]
    module = study["resultsSection"]["adverseEventsModule"]
    return {
        "nct_id": identification["nctId"],
        "title": identification.get("briefTitle"),
        "source": source,
        "adverse_event_time_frame": module.get("timeFrame", ""),
        "adverse_event_frequency_threshold_percent": number(module.get("frequencyThreshold")),
        "adverse_event_note": module.get("description", ""),
        "adverse_event_totals": [{
            "arm": group["title"],
            "serious_affected": group.get("seriousNumAffected"), "serious_at_risk": group.get("seriousNumAtRisk"),
            "other_affected": group.get("otherNumAffected"), "other_at_risk": group.get("otherNumAtRisk"),
            "deaths": group.get("deathsNumAffected"), "deaths_at_risk": group.get("deathsNumAtRisk"),
        } for group in module["eventGroups"]],
        "flow": flow(study),
        "outcomes": outcomes(study),
        "adverse_events": adverse_events(study),
    }


def measure(table, title):
    """The one measure whose title starts with `title`; an error if none or several."""
    found = [m for m in table["outcomes"] if m["measure"].startswith(title)]
    if len(found) != 1:
        raise KeyError("{} measures start with {!r}".format(len(found), title))
    return found[0]


def _arm(rows, arm):
    """Rows for an arm named exactly, else by prefix ("Arm C" for "Arm C (Capecitabine) ...")."""
    exact = [r for r in rows if r["arm"] == arm]
    return exact or [r for r in rows if r["arm"].startswith(arm)]


def value(table, title, arm, klass=None):
    """The one row of a measure for an arm (and class); an error if ambiguous."""
    rows = _arm([r for r in measure(table, title)["rows"] if klass is None or r["class"] == klass], arm)
    if len(rows) != 1:
        raise KeyError("{} rows for {!r}, arm {!r}, class {!r}".format(len(rows), title, arm, klass))
    return rows[0]


def events(table, term, arm, serious=False):
    rows = _arm([r for r in table["adverse_events"] if r["term"] == term and r["serious"] == serious], arm)
    if len(rows) != 1:
        raise KeyError("{} adverse-event rows for {!r}, arm {!r}".format(len(rows), term, arm))
    return rows[0]
