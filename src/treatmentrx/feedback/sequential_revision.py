"""Paired development diagnostic for continuation-targeted inference.

Both methods evaluate the same frozen policy and inference patients. This small
study is for method development; it cannot certify coverage or clinical use.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import statistics
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from treatmentrx.feedback.uncertainty_validation import (
    ValidationProtocol, prepare_replication, _replication, failure_result, summarize,
)


@dataclass(frozen=True)
class SequentialProtocol:
    sizes: tuple = (600, 2400)
    scenarios: tuple = ("baseline", "delayed_harm", "omitted_modifier")
    replications: int = 3
    bootstrap: int = 19
    seed: int = 20330927

    def manifest(self):
        if (not self.sizes or len(set(self.sizes)) != len(self.sizes) or
                any(type(n) is not int or n < 600 for n in self.sizes) or
                len(set(self.scenarios)) != len(self.scenarios)):
            raise ValueError("Distinct sample sizes >=600 and scenarios required")
        for n in self.sizes:
            self.validation(n)
        return dict(config=asdict(self), version="continuation-development-v1",
            target="Q^pi conditional contrasts, common frozen continuation policy for both methods",
            partitions="25% policy learning / 25% model selection / 30% inference / 20% final test",
            reference="v3 immediate-reward-selected FQE basis, selected on the full development half",
            revision="DR cross-fitted continuation targets; action-balanced sequential-value CV; 8/30-term first-stage bases",
            selection="paired one-SE rule on common out-of-fold DR targets; no inference or test outcomes",
            seed_schedule="seed + size_index*10000019 + replicate*100003; paired across scenarios/methods",
            bootstrap="whole patients; refit preprocessing, nuisance cross-fitting, propensity and both value stages",
            purpose="Method development; not a new locked assessment",
            unavailable="Retain every dataset and resample failure; no complete-case coverage claim",
            clinical_release=False)

    def validation(self, n):
        return ValidationProtocol(patients=n, replications=self.replications, bootstrap=self.bootstrap,
            seed=self.seed+list(self.sizes).index(n)*10000019, scenarios=self.scenarios,
            inference_spec="selected_sequential", overlap_rule="wilson_local", version="sequential-value-v1")


def _paired(task):
    protocol, n, scenario, index = task
    config = protocol.validation(n)
    try:
        prepared = prepare_replication(config, scenario, index)
    except (ValueError, ArithmeticError) as error:
        failed = failure_result(config, index, error)
        return dict(reference=failed, sequential=failed)
    return dict(reference=_replication(replace(config, inference_spec="selected_modifier"), scenario, index, prepared),
                sequential=_replication(config, scenario, index, prepared))


def _point_errors(rows):
    by_stage = {"0": [], "1": []}
    for row in rows:
        bands = row.get("inference", {})
        if "point" not in bands:
            continue
        probes = {(p["probe"], p["stage"]): p["true_values"]
                  for p in row["methods"]["split_bootstrap_max"]["probes"]}
        errors = {"0": [], "1": []}
        for (name, stage, a, b), estimate in zip(bands["family"], bands["point"]):
            truth = probes[name, stage]
            errors[str(stage)].append((estimate-(truth[a]-truth[b]))**2)
        for stage in errors:
            by_stage[stage].append(statistics.mean(errors[stage])**.5)
    return {stage: dict(available_datasets=len(values), mean_probe_contrast_rmse=statistics.mean(values) if values else None)
            for stage, values in by_stage.items()}


def run_sequential_revision(protocol, output, workers=2, progress=None):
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
                for row in pool.map(_paired, tasks):
                    rows.append(row)
                    if progress:
                        progress(f'{scenario}, N={n}: {len(rows)}/{protocol.replications} paired datasets')
                result['cells'][f'{scenario}:n={n}'] = dict(replications=rows, summary={
                    method: dict(metrics=summarize([r[method] for r in rows], protocol.validation(n)),
                                 point_errors=_point_errors([r[method] for r in rows]),
                                 selected=[r[method].get('selected_inference_spec') for r in rows],
                                 selection_supported=sum(r[method]['selection_support_passed'] for r in rows))
                    for method in ('reference', 'sequential')})
                paths[1].write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    result['status'] = 'completed_development_diagnostic'
    paths[1].write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    table = []
    for cell, report in result['cells'].items():
        for method, summary in report['summary'].items():
            metrics = summary['metrics']['split_bootstrap_max']
            coverage = metrics['simultaneous_coverage']
            error = summary['point_errors']['0']['mean_probe_contrast_rmse']
            table.append(f'<tr><td>{html.escape(cell)}</td><td>{method}</td>'
                f'<td>{summary["selection_supported"]}/{protocol.replications}</td>'
                f'<td>{"unavailable" if error is None else format(error, ".4f")}</td>'
                f'<td>{coverage["events"]}/{coverage["n"]}</td><td>{html.escape(str(summary["selected"]))}</td></tr>')
    body = '''<!doctype html><html lang="en"><meta charset="utf-8"><title>Continuation-value redesign</title>
<style>body{max-width:1200px;margin:40px auto;padding:0 20px;font:16px/1.6 system-ui;color:#193044}table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #ccd;padding:8px;text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}aside{background:#fff2d7;padding:16px}</style>
<h1>Continuation-value redesign: development diagnostic</h1>
<aside>Synthetic research only. Small diagnostic study; coverage and clinical readiness are not established.</aside>
<p>Both methods use identical policy, inference and final-test patients. The reference uses immediate-reward model selection; the revision selects against cross-fitted sequential targets. Each dataset retains every fit/resample failure. RMSE is descriptive across available point fits and fixed probes, not all patient histories.</p>
<table><tr><th>Cell</th><th>Method</th><th>Policy and model selection supported</th><th>Stage-0 contrast RMSE</th><th>Full-family coverage (max bands)</th><th>Selected models</th></tr>'''
    path.write_text(body+''.join(table)+'</table><h2>Recorded protocol</h2><pre>'+html.escape(json.dumps(manifest, indent=2))+'</pre></html>', encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='artifacts/sequential_value_development.html')
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    report = run_sequential_revision(SequentialProtocol(), args.output, args.workers,
                                     progress=lambda message: print(message, flush=True))
    print(report['status'])


if __name__ == '__main__':
    main()
