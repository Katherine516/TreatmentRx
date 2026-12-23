"""Fresh-seed paired ablation of sequential nuisance stabilization.

Version 1, stabilized nuisances alone, and stabilization plus a smaller
interaction candidate share policies and patient partitions. Development only.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from treatmentrx.feedback.sequential_revision import _point_errors
from treatmentrx.feedback.uncertainty_validation import (
    ValidationProtocol, prepare_replication, _replication, failure_result, summarize,
)

PROCEDURES = dict(previous="selected_sequential", stabilized_pair="selected_stable_pair",
                  stabilized_library="selected_stable")


@dataclass(frozen=True)
class StabilityProtocol:
    sizes: tuple = (600, 2400)
    scenarios: tuple = ("baseline", "nonlinear", "delayed_harm", "omitted_modifier")
    replications: int = 3
    bootstrap: int = 19
    seed: int = 20341013

    def validation(self, n):
        return ValidationProtocol(patients=n, replications=self.replications, bootstrap=self.bootstrap,
            seed=self.seed+list(self.sizes).index(n)*10000019, scenarios=self.scenarios,
            inference_spec="selected_stable", overlap_rule="wilson_local", version="sequential-stability-v2")

    def manifest(self):
        if (not self.sizes or len(set(self.sizes)) != len(self.sizes) or
                any(type(n) is not int or n < 600 for n in self.sizes)):
            raise ValueError("Distinct sample sizes >=600 required")
        schedules = []
        for n in self.sizes:
            config = self.validation(n)
            schedules.append({config.seed+i*100003 for i in range(self.replications)})
        old = {seed+i*100003 for seed,count in ((20261001,20), (20261117,20), (20261203,20),
            (20270123,12), (20270211,50), (20270301,200)) for i in range(count)}
        old |= {20330927+j*10000019+i*100003 for j in range(2) for i in range(3)}
        if any(s & old for s in schedules) or any(schedules[i] & schedules[j]
                for i in range(len(schedules)) for j in range(i)):
            raise ValueError("Fresh disjoint seed schedules required")
        return dict(config=asdict(self), version="sequential-stability-development-v2",
            procedures=PROCEDURES,
            first_stage_candidates="previous 8/30; stabilized pair 8/30; stabilized library 8/14/30 terms",
            stable_terminal="13 common terms + 13 deviations per non-reference dose; fixed partial-pooling penalties",
            stable_assignment="fixed ridge 0.25 for first-stage selection and terminal assignment; raw probabilities",
            penalties=dict(common_optional=1., deviation_core=.5, deviation_optional=2.,
                           protected_intercept_and_modifier=1e-8, first_stage_optional=.1),
            support=">=9 unique patients/dose, >39 total for pooled terminal; modifier variation per dose; raw overlap floor 0.05",
            partitions="25% policy / 25% sequential selection / 30% inference / 20% final evaluation",
            target="conditional Q^pi dose contrasts with the same frozen continuation for every method",
            selection="development-only action-balanced sequential DR loss; least-complex valid model within paired 1SE of best",
            bootstrap="whole-patient resampling; grouped nuisance refits, no policy or specification re-selection",
            errors="complete-case paired point errors report common availability; operational coverage retains all failures",
            seed_schedule="seed + size_index*10000019 + replicate*100003; paired across scenarios and methods",
            purpose="Small development ablation; not an independent locked assessment or clinical validation",
            clinical_release=False)


def _ablation(task):
    protocol, n, scenario, index = task
    config = protocol.validation(n)
    try:
        prepared = prepare_replication(config, scenario, index)
    except (ValueError, ArithmeticError) as error:
        return {name: failure_result(config, index, error) for name in PROCEDURES}
    return {name: _replication(replace(config, inference_spec=selector), scenario, index, prepared)
            for name, selector in PROCEDURES.items()}


def summarize_ablation(rows, config):
    common = [row for row in rows if all("point" in row[name]["inference"] for name in PROCEDURES)]
    result = dict(common_point_fit_datasets=len(common), total_datasets=len(rows), methods={})
    for name in PROCEDURES:
        values = [r[name] for r in rows]
        failures = {}
        for r in values:
            band = r["inference"]
            for reason in ([band["reason"]] if "reason" in band else []) + [x["reason"] for x in band.get("failures", [])]:
                # Count datasets by failure class; do not treat bootstrap draws
                # or the six correlated probes as independent experiments.
                kind = reason.split(":")[0]
                failures.setdefault(kind, set()).add(r["replication"])
        result["methods"][name] = dict(metrics=summarize(values, config),
            available_point_errors=_point_errors(values),
            paired_point_errors=_point_errors([r[name] for r in common]),
            selected=[r.get("selected_inference_spec") for r in values],
            model_selection_supported=sum(r.get("inference_selection", {}).get("selection_support_passed", False) for r in values),
            policy_and_selection_supported=sum(r["selection_support_passed"] for r in values),
            interval_available=sum(r["methods"]["split_bootstrap_max"]["interval_available"] for r in values),
            usable_inference=sum(r["selection_support_passed"] and r["methods"]["split_bootstrap_max"]["interval_available"] for r in values),
            failure_datasets={key: len(ids) for key, ids in failures.items()})
    return result


def run_stability(protocol, output, workers=3, progress=None):
    path = Path(output)
    paths = [path, path.with_suffix('.json'), path.with_suffix('.protocol.json')]
    if path.suffix != '.html' or any(p.exists() for p in paths):
        raise ValueError("Choose a fresh HTML output path")
    if type(workers) is not int or workers not in range(1, 5):
        raise ValueError("Use 1–4 workers")
    manifest = protocol.manifest()
    root = Path(__file__).resolve().parents[1]
    manifest['source_hashes'] = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ('estimation', 'simulation', 'feedback') for p in sorted((root/folder).glob('*.py'))}
    manifest['protocol_hash'] = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    paths[2].write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    result = dict(protocol=manifest, cells={}, status='running', clinical_release=False)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for n in protocol.sizes:
            for scenario in protocol.scenarios:
                rows = []
                tasks = [(protocol, n, scenario, i) for i in range(protocol.replications)]
                for row in pool.map(_ablation, tasks):
                    rows.append(row)
                    if progress:
                        progress(f'{scenario}, N={n}: {len(rows)}/{protocol.replications} paired datasets')
                result['cells'][f'{scenario}:n={n}'] = dict(replications=rows,
                    summary=summarize_ablation(rows, protocol.validation(n)))
                paths[1].write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    result['status'] = 'completed_development_ablation'
    paths[1].write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    table = []
    for cell, report in result['cells'].items():
        summary = report['summary']
        for name, row in summary['methods'].items():
            metrics = row['metrics']['split_bootstrap_max']
            error = row['paired_point_errors']['0']['mean_probe_contrast_rmse']
            table.append(f'<tr><td>{html.escape(cell)}</td><td>{name}</td>'
                f'<td>{row["model_selection_supported"]}/{protocol.replications}</td>'
                f'<td>{row["interval_available"]}/{protocol.replications}</td>'
                f'<td>{row["usable_inference"]}/{protocol.replications}</td>'
                f'<td>{"unavailable" if error is None else format(error, ".4f")} (n={summary["common_point_fit_datasets"]})</td>'
                f'<td>{metrics["simultaneous_coverage"]["events"]}/{protocol.replications}</td>'
                f'<td>{html.escape(str(row["selected"]))}</td></tr>')
    body = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sequential inference stabilization</title><style>body{max-width:1350px;margin:40px auto;padding:0 20px;font:16px/1.6 system-ui;color:#193044}.table{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #ccd;padding:8px;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}aside{background:#fff2d7;padding:16px}</style>
<h1>Smaller interactions and stable terminal regressions</h1><aside>Synthetic development diagnostic. No clinical authorization or calibrated-coverage claim.</aside>
<p>Identical frozen policies and partitions compare the previous procedure, stabilized nuisances alone, and stabilization plus a 14-term interaction candidate. RMSE uses only datasets with available point fits for all three procedures; its denominator is shown. Operational coverage retains every failed dataset and resample.</p>
<p>Usable inference requires both policy/model selection support and available bands. Availability does not establish accuracy. Three datasets per cell and 19 bootstrap draws are development diagnostics only.</p><div class="table"><table><tr><th>Cell</th><th>Procedure</th><th>Model selection supported</th><th>Bands available</th><th>Usable inference</th><th>Paired first-stage contrast RMSE</th><th>Family coverage (max)</th><th>Selected models</th></tr>'''
    path.write_text(body+''.join(table)+'</table></div><h2>Recorded protocol</h2><pre>'+html.escape(json.dumps(manifest, indent=2))+'</pre></html>', encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='artifacts/sequential_stability_development.html')
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    report = run_stability(StabilityProtocol(), args.output, args.workers,
                           progress=lambda message: print(message, flush=True))
    print(report['status'])


if __name__ == '__main__':
    main()
