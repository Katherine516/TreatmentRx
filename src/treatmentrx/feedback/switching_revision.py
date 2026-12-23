"""Fresh paired evaluation after independent profile-audit size planning."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from treatmentrx.feedback.sequential_revision import _point_errors
from treatmentrx.feedback.uncertainty_validation import ValidationProtocol, prepare_replication, _replication, failure_result, summarize
from treatmentrx.simulation.uncertainty_scenarios import Scenario

PROCEDURES=dict(previous_library='selected_calibrated',boundary_only='switching_continuation',augmented_library='selected_boundary')


@dataclass(frozen=True)
class SwitchingProtocol:
    audit_patients: int
    sizing_protocol_hash: str
    audit_size_control_qualified: bool
    sizing_result_sha256: str = ''
    patients: int = 2400
    replications: int = 3
    bootstrap: int = 19
    scenarios: tuple = ('baseline','nonlinear','delayed_harm','omitted_modifier','rare_high_dose')
    seed: int = 20600131
    audit_seed: int = 20640031

    def validation(self):
        return ValidationProtocol(patients=self.patients,replications=self.replications,bootstrap=self.bootstrap,
            seed=self.seed,scenarios=self.scenarios,inference_spec='selected_boundary',profile_checks=True,
            overlap_rule='wilson_local',version='switching-continuation-development-v1')

    def manifest(self):
        if type(self.audit_patients) is not int or not 240<=self.audit_patients<1000000:
            raise ValueError('Audit size must be an integer from 240 to 999999')
        if not self.sizing_protocol_hash or type(self.audit_size_control_qualified) is not bool:
            raise ValueError('Completed sizing provenance required')
        validation=self.validation().manifest()
        validation['split']='25% policy/assignment; 25% sequential selection; 30% inference; 20% final test; additional independent profile audit'
        return dict(config=asdict(self),validation=validation,procedures=PROCEDURES,
            partitions='25% policy/assignment selection; 25% sequential model selection; 30% inference; 20% final test; additional independent audit cohort',
            audit_size='Smallest baseline control-qualified size from prior sizing; maximum planned grid size if none qualifies, explicitly flagged as unqualified',
            independence='New cohorts and seed schedules, no sizing outcomes reused in candidate selection or validation',
            transition='Dose-specific 14-term regressions for activity, prior response and toxicity; nine joint empirical-residual bins; invariant age/sex/renal/modifier',
            first_stage='Learned policy-integrated continuation offset plus 14-term regression of corrected-target residuals',
            selection='Same held-out action-balanced corrected sequential-value loss and paired one-SE rule; augmented library appends boundary candidate last',
            complexity='Boundary candidate has additional learned transition coefficients; listed after all ordinary regression candidates',
            forced_candidate='Single-candidate development-fold support screening still required; no bypass of selection-fold support failures',
            bootstrap='Refit transition regressions, empirical residual nodes, terminal nuisances and residual regression in every patient bootstrap',
            support='Reject any integrated successor with chosen-dose raw assignment <.05; preserve existing support and profile gates',
            caveat='A control-qualified audit N conditional on a different frozen pilot need not have sufficient precision for these new policies',
            purpose='Small synthetic development ablation; no clinical authorization or coverage certification',clinical_release=False)


def from_sizing(path):
    data=Path(path).read_bytes()
    report=json.loads(data)
    if report.get('status')!='completed_prospective_sizing_diagnostic':
        raise ValueError('Audit sizing must complete before boundary comparison')
    manifest=dict(report['protocol']); fingerprint=manifest.pop('protocol_hash')
    if hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()!=fingerprint:
        raise ValueError('Invalid sizing protocol fingerprint')
    chosen=report['scenarios']['baseline']['summary']['selected_audit_size']
    if chosen is not None and (chosen not in manifest['config']['sizes'] or
            not report['scenarios']['baseline']['summary']['sizes'][str(chosen)]['satisfies_planning_criteria']):
        raise ValueError('Selected audit size lacks recorded planning support')
    size=chosen or max(manifest['config']['sizes'])
    return SwitchingProtocol(size,fingerprint,chosen is not None,hashlib.sha256(data).hexdigest())


def _paired(task):
    protocol,scenario,index=task
    config=protocol.validation()
    try:
        prepared=prepare_replication(config,scenario,index)
    except (ValueError,ArithmeticError) as error:
        return {name:failure_result(config,index,error) for name in PROCEDURES}
    audit=[replace(p,patient_index=30000000+index*1000000+p.patient_index)
           for p in Scenario(scenario).cohort(protocol.audit_patients,protocol.audit_seed+index*100003)]
    results={name:_replication(replace(config,inference_spec=selector),scenario,index,prepared,audit_override=audit)
             for name,selector in PROCEDURES.items()}
    # Identity arrays can be very large. Preserve deterministic hashes/ranges,
    # the seed and count in artifacts, after the runtime disjointness checks.
    for result in results.values():
        result['external_audit_seed']=protocol.audit_seed+index*100003
        for container,key in ((result.get('partitions',{}),'profile_audit'),(result.get('profile_audit',{}),'audit_patient_ids')):
            if key in container:
                ids=container[key]
                container[key]=dict(count=len(ids),minimum=min(ids),maximum=max(ids),
                    sha256=hashlib.sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest())
    return results


def summary(rows,config,procedures=PROCEDURES):
    common=[r for r in rows if all('point' in r[name]['inference'] for name in procedures)]
    result={}
    for name in procedures:
        values=[r[name] for r in rows]
        statuses={}
        for r in values:
            for p in r.get('profile_audit',{}).get('profiles',{}).values():
                statuses[p['status']]=statuses.get(p['status'],0)+1
        result[name]=dict(metrics=summarize(values,config),
            paired_point_errors=_point_errors([r[name] for r in common]),common_point_fit_datasets=len(common),
            available_point_errors=_point_errors(values),selected=[r.get('selected_inference_spec') for r in values],
            selection_supported=sum(r['selection_support_passed'] for r in values),
            usable_inference=sum(r['selection_support_passed'] and r['methods']['split_bootstrap_max']['interval_available'] for r in values),
            profile_status_counts=statuses,
            missing_profile_audit_datasets=sum('profile_audit' not in r for r in values),
            before_guard_recommendations=sum(p.get('decision_before_profile_check',p['decision'])['status']=='research_recommend'
                for r in values for p in r['methods']['split_bootstrap_max']['probes']))
    return result


def run_revision(protocol,output,workers=3,progress=None):
    path=Path(output); paths=[path,path.with_suffix('.json'),path.with_suffix('.protocol.json')]
    if path.suffix!='.html' or any(p.exists() for p in paths):
        raise ValueError('Choose a fresh HTML output path')
    if type(workers) is not int or workers not in range(1,5):
        raise ValueError('Use 1–4 workers')
    manifest=protocol.manifest()
    root=Path(__file__).resolve().parents[1]
    manifest['source_hashes']={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ('estimation','feedback','simulation') for p in sorted((root/folder).glob('*.py'))}
    manifest['protocol_hash']=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    path.parent.mkdir(parents=True,exist_ok=True)
    paths[2].write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    report=dict(protocol=manifest,status='running',scenarios={},clinical_release=False)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for scenario in protocol.scenarios:
            rows=[]
            for row in pool.map(_paired,[(protocol,scenario,i) for i in range(protocol.replications)]):
                rows.append(row)
                if progress:progress(f'{scenario}: {len(rows)}/{protocol.replications} paired datasets')
            report['scenarios'][scenario]=dict(replications=rows,summary=summary(rows,protocol.validation()))
            paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    report['status']='completed_boundary_development_diagnostic'
    paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    table=[]
    for scenario,cell in report['scenarios'].items():
        for name,s in cell['summary'].items():
            metric=s['metrics']['split_bootstrap_max']; error=s['paired_point_errors']['0']['mean_probe_contrast_rmse']
            table.append(f'<tr><td>{scenario}</td><td>{name}</td><td>{s["usable_inference"]}/{protocol.replications}</td>'
                f'<td>{"unavailable" if error is None else format(error,".5f")} (n={s["common_point_fit_datasets"]})</td>'
                f'<td>{metric["simultaneous_coverage"]["events"]}/{protocol.replications}</td>'
                f'<td>{s["before_guard_recommendations"]} → {metric["recommendation_count"]}</td><td>{html.escape(str(s["profile_status_counts"]))}</td></tr>')
    body='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Continuation-policy switching revision</title><style>body{max-width:1350px;margin:40px auto;padding:0 20px;font:16px/1.6 system-ui}table{border-collapse:collapse;font-size:13px}td,th{border:1px solid #ccd;padding:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere}aside{background:#fff2d7;padding:15px}</style><h1>Boundary-aware first-stage continuation</h1><aside>Synthetic development comparison only. No clinical authorization or calibrated-coverage claim.</aside><p>Previous library, forced boundary candidate, and augmented library share policies, assignment selection, patient partitions, bootstrap seeds and additional independent audit patients. The boundary candidate learns transitions from training data and integrates the frozen continuation policy across joint residual nodes. Failed fits and resamples remain in coverage denominators.</p><table><tr><th>Scenario</th><th>Procedure</th><th>Usable before audit</th><th>Paired first-stage RMSE</th><th>Family coverage</th><th>Recommendations before → after audit</th><th>Audit statuses</th></tr>'''
    body+=''.join(table)+'</table><h2>Full summaries</h2><pre>'+html.escape(json.dumps({s:c['summary'] for s,c in report['scenarios'].items()},indent=2))+'</pre><h2>Frozen protocol</h2><pre>'+html.escape(json.dumps(manifest,indent=2))+'</pre></html>'
    path.write_text(body,encoding='utf-8')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizing',default='artifacts/profile_audit_sizing.json')
    parser.add_argument('--output',default='artifacts/switching_continuation_development.html')
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    run_revision(from_sizing(args.sizing),args.output,args.workers,progress=lambda s:print(s,flush=True))


if __name__=='__main__':
    main()
