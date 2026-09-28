"""Fresh paired contrast-selection diagnostic with an untouched profile audit."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import tarfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from treatmentrx.estimation.assignment_calibration import AssignmentSpec
from treatmentrx.estimation.policy_evaluation import fit_policy_evaluation
from treatmentrx.feedback.continuation_diagnostics import diagnose_boundary
from treatmentrx.feedback.switching_revision import from_sizing, summary
from treatmentrx.feedback.uncertainty_validation import ValidationProtocol, prepare_replication, _replication, failure_result, probes
from treatmentrx.simulation.uncertainty_scenarios import Scenario

PROCEDURES = dict(value_selection='selected_boundary',contrast_selection='selected_contrast')


@dataclass(frozen=True)
class ContrastProtocol:
    audit_patients: int
    sizing_protocol_hash: str
    sizing_result_sha256: str
    audit_size_control_qualified: bool
    patients: int = 2400
    replications: int = 3
    bootstrap: int = 19
    scenarios: tuple = ('baseline','nonlinear','delayed_harm','omitted_modifier','rare_high_dose')
    seed: int = 20750143
    audit_seed: int = 21790149

    def validation(self):
        return ValidationProtocol(patients=self.patients,replications=self.replications,bootstrap=self.bootstrap,
            scenarios=self.scenarios,seed=self.seed,inference_spec='selected_contrast',profile_checks=True,
            overlap_rule='wilson_local',version='sequential-contrast-development-v1')

    def manifest(self):
        validation=self.validation().manifest()
        if (type(self.audit_patients) is not int or not 240<=self.audit_patients<1000000 or
                not self.sizing_protocol_hash or not self.sizing_result_sha256 or
                type(self.audit_seed) is not int or type(self.audit_size_control_qualified) is not bool):
            raise ValueError('Independent audit size, seed and sizing provenance required')
        train_seeds={self.seed+i*100003 for i in range(self.replications)}
        audit_seeds={self.audit_seed+i*100003 for i in range(self.replications)}
        if train_seeds & audit_seeds:
            raise ValueError('Training and audit seed schedules overlap')
        validation['split']='25% policy/assignment; 25% selection; 30% inference; 20% final test; additional independent profile audit'
        return dict(config=asdict(self),validation=validation,procedures=PROCEDURES,
            objective='Uniform mean squared feasible-pair contrast error within each patient, then mean across patients; per-visit scale',
            score='U_a=m_a+I(A0=a)/e_a*(Z-m_a); compare (U_a-U_b)/2 to candidate contrast; common training-only 14-term m and corrected sequential Z',
            selection='Paired one-SE heuristic; unchanged 8/14/30-term plus boundary library; no profile/boundary weighting or oracle/audit input',
            comparator='Unchanged action-balanced value objective with same library, policy, assignment specifications, partitions and bootstrap seeds',
            diagnostics='After both procedures finish, refit the fixed boundary candidate on inference patients and decompose error on final-test histories and prespecified probes using simulator-only 2x2 transition/terminal oracle interventions',
            diagnosis_target='Fixed boundary candidate, even if neither selector chooses it; not an attribution for an ordinary selected regression',
            seed_schedule='seed+i*100003 and audit_seed+i*100003; scenarios paired, not independent across scenarios',
            support='Raw .05 floor and fail-closed selection, resample and profile screens unchanged; no trimming',
            uncertainty='19 bootstrap draws and three datasets per scenario are development diagnostics, not calibrated coverage evidence',
            audit_size_caveat='Prior pilot control-qualified size does not guarantee precision for every new fitted policy',
            clinical_release=False)


def _paired(task):
    protocol,scenario,index=task
    config=protocol.validation()
    try:
        prepared=prepare_replication(config,scenario,index)
    except (ValueError,ArithmeticError) as error:
        return dict(procedures={name:failure_result(config,index,error) for name in PROCEDURES},
                    diagnosis=dict(status='unavailable',reason=str(error)))
    audit=[replace(p,patient_index=40000000+index*1000000+p.patient_index)
        for p in Scenario(scenario).cohort(protocol.audit_patients,protocol.audit_seed+index*100003)]
    results={name:_replication(replace(config,inference_spec=selector),scenario,index,prepared,audit_override=audit)
        for name,selector in PROCEDURES.items()}
    # Oracle diagnostics are strictly downstream of all selections and audits.
    try:
        specifications=tuple(AssignmentSpec(**s) for s in results['contrast_selection'].get('assignment_specifications',[]))
        development,inference,final_test,*_=prepared
        model=fit_policy_evaluation(inference,prepared[7],development_ids=[p.patient_index for p in development],
            inference_spec='switching_continuation',assignment_specs=specifications)
        diagnosis=diagnose_boundary(model,Scenario(scenario),final_test,probes(),
            forbidden_ids=[p.patient_index for p in development+audit])
    except (ValueError,ArithmeticError) as error:
        diagnosis=dict(status='unavailable',reason=str(error),clinical_release=False)
    for result in results.values():
        result['external_audit_seed']=protocol.audit_seed+index*100003
        for container,key in ((result.get('partitions',{}),'profile_audit'),(result.get('profile_audit',{}),'audit_patient_ids')):
            if key in container:
                ids=container[key]
                container[key]=dict(count=len(ids),minimum=min(ids),maximum=max(ids),
                    sha256=hashlib.sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest())
    return dict(procedures=results,diagnosis=diagnosis)


def run_revision(protocol, output, workers=3, progress=None):
    path=Path(output)
    paths=[path,path.with_suffix('.json'),path.with_suffix('.protocol.json'),path.with_suffix('.source.tar.gz')]
    if path.suffix!='.html' or any(p.exists() for p in paths):
        raise ValueError('Choose a fresh HTML output path')
    if type(workers) is not int or workers not in range(1,5):
        raise ValueError('Use 1–4 workers')
    manifest=protocol.manifest()
    root=Path(__file__).resolve().parents[1]
    files=sorted(root.rglob('*.py'))
    manifest['source_hashes']={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    manifest['protocol_hash']=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    path.parent.mkdir(parents=True,exist_ok=True)
    paths[2].write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    with tarfile.open(paths[3],'w:gz') as archive:
        for p in files:
            archive.add(p,arcname='src/treatmentrx/'+str(p.relative_to(root)))
    report=dict(protocol=manifest,status='running',scenarios={},clinical_release=False)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for scenario in protocol.scenarios:
            rows=[]
            for row in pool.map(_paired,[(protocol,scenario,i) for i in range(protocol.replications)]):
                rows.append(row)
                if progress: progress(f'{scenario}: {len(rows)}/{protocol.replications} paired datasets')
            report['scenarios'][scenario]=dict(replications=rows,
                summary=summary([r['procedures'] for r in rows],protocol.validation(),PROCEDURES))
            paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    report['status']='completed_contrast_development_diagnostic'
    paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    table=[]
    for scenario,cell in report['scenarios'].items():
        for name,s in cell['summary'].items():
            metric=s['metrics']['split_bootstrap_max']
            error=s['paired_point_errors']['0']['mean_probe_contrast_rmse']
            table.append(f'<tr><td>{html.escape(scenario)}</td><td>{name}</td><td>{s["usable_inference"]}/{protocol.replications}</td>'
                f'<td>{"unavailable" if error is None else format(error,".5f")} (n={s["common_point_fit_datasets"]})</td>'
                f'<td>{metric["simultaneous_coverage"]["events"]}/{protocol.replications}</td>'
                f'<td>{html.escape(str(s["selected"]))}</td><td>{html.escape(str(s["profile_status_counts"]))}</td></tr>')
    body='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Sequential dose-contrast selection</title><style>body{max-width:1350px;margin:40px auto;padding:0 20px;font:16px/1.6 system-ui}table{border-collapse:collapse;font-size:13px}td,th{border:1px solid #ccd;padding:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere}aside{background:#fff2d7;padding:16px}</style><h1>Sequential dose-contrast selection</h1><aside>Synthetic development only. No clinical authorization or calibrated-coverage claim.</aside><p>Same candidate library and frozen policy; only the model-selection loss changes. Every candidate is scored with a common, honestly trained augmented dose-contrast target. Failed datasets and resamples are retained. Oracle diagnostics happen after both procedures and cannot change their results.</p><table><tr><th>Scenario</th><th>Procedure</th><th>Usable before audit</th><th>Paired stage-0 contrast RMSE</th><th>Full-family coverage</th><th>Selected models</th><th>Local audit</th></tr>'''
    body+=''.join(table)+'</table><h2>Summaries</h2><pre>'+html.escape(json.dumps({s:c['summary'] for s,c in report['scenarios'].items()},indent=2))+'</pre>'
    body+='<h2>Fixed boundary-candidate oracle diagnostics</h2><p>Residual + terminal + transition + interaction = total signed error. These are compensating accounting components, not causal attributions; RMS components do not add. Diagnostics concern the fixed boundary candidate, even when a selector chooses another model. Final-test histories are now consumed for development diagnostics and are not reusable as a future confirmatory test.</p><pre>'+html.escape(json.dumps({s:[r['diagnosis'] for r in c['replications']] for s,c in report['scenarios'].items()},indent=2))+'</pre>'
    body+='<h2>Frozen protocol</h2><pre>'+html.escape(json.dumps(manifest,indent=2))+'</pre></html>'
    path.write_text(body,encoding='utf-8')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizing',default='artifacts/profile_audit_sizing.json')
    parser.add_argument('--output',default='artifacts/contrast_selection_development.html')
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    sized=from_sizing(args.sizing)
    protocol=ContrastProtocol(sized.audit_patients,sized.sizing_protocol_hash,sized.sizing_result_sha256,sized.audit_size_control_qualified)
    run_revision(protocol,args.output,args.workers,progress=lambda message:print(message,flush=True))


if __name__=='__main__':
    main()
