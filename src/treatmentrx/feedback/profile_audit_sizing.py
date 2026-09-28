"""Prospective independent-audit sizing, with explicit simulator-only controls.

Controls quantify this screen's operating characteristics, not clinical power.
Neither oracle quantities nor audit outcomes enter fitted-agent estimation.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import statistics
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from treatmentrx.estimation.assignment_calibration import fit_assignment, select_assignment_specifications
from treatmentrx.estimation.inference_design import InferenceDesign
from treatmentrx.estimation.policy_evaluation import fit_policy_evaluation
from treatmentrx.estimation.profile_adequacy import ProfileCheckSpec, in_profile_neighborhood, summarize_profile_groups
from treatmentrx.estimation.regimen_study import raw_probabilities, SUPPORT_FLOOR
from treatmentrx.estimation.sequential_selection import select_sequential_specification
from treatmentrx.feedback.uncertainty_validation import ValidationProtocol, prepare_replication, sequential_development_split, probes, wilson
from treatmentrx.simulation.dose_cohort import B, feasible_actions
from treatmentrx.simulation.uncertainty_scenarios import Scenario, TRANSITIONS

CONTROLS=("correct_oracle_control","biased_oracle_control","fitted_agent")


@dataclass(frozen=True)
class AuditSizingProtocol:
    sizes: tuple = (240,960,3840,15360,61440)
    scenarios: tuple = ("baseline","rare_high_dose","omitted_modifier")
    replications: int = 40
    training_patients: int = 2400
    training_seed: int = 20500111
    audit_seed: int = 20510009
    bias_per_visit: float = .04
    desired_power: float = .80
    maximum_false_pass: float = .10

    def manifest(self):
        if (tuple(sorted(set(self.sizes))) != self.sizes or not self.sizes or
                any(type(n) is not int or not 24 <= n < 1000000 for n in self.sizes) or
                type(self.replications) is not int or self.replications < 2):
            raise ValueError("Increasing unique audit sizes and >=2 replications required")
        if not math.isfinite(self.bias_per_visit) or self.bias_per_visit <= ProfileCheckSpec().tolerance:
            raise ValueError("Bias control must exceed the equivalence tolerance")
        if not 0 < self.desired_power < 1 or not 0 < self.maximum_false_pass < 1:
            raise ValueError("Invalid prospective sizing criteria")
        ValidationProtocol(patients=self.training_patients,replications=2,bootstrap=19,
                           scenarios=self.scenarios,inference_spec="selected_calibrated")
        return dict(config=asdict(self),version="independent-profile-sizing-v1",screen=asdict(ProfileCheckSpec()),
            frozen_training="One independently trained policy/assignment/outcome pipeline per scenario; training uncertainty is not averaged over",
            audit_schedule="audit_seed + replicate*100003; nested prefixes share patients across sizes; paired scenarios",
            identities="Audit IDs start at 10000000 + replicate*1000000; disjoint from all pilot-training IDs",
            control_truth="Correct control uses exact simulated Q^pi and assignment probabilities; biased control adds .04 utility/visit to B first-stage predictions only",
            oracle_boundary="Simulator quantities are used ONLY for named sizing controls, never fitted-agent training or model selection",
            selection_rule="Smallest tested size with Wilson lower family-equivalence power >=.80 and upper probability of ANY biased-profile false pass <=.10",
            uncertainty="Pointwise 95% Wilson Monte Carlo intervals; exploratory grid selection, not simultaneous confirmation",
            operational="Fitted agent audited with estimated nuisances; failed pilot fits/folds remain unavailable",
            limitations="Conditional on one frozen pilot per scenario and correct-control simulator; no real-cohort power claim; no size selected if criteria fail",
            clinical_release=False)


def fit_pilot(protocol, scenario_name):
    config=ValidationProtocol(patients=protocol.training_patients,replications=2,bootstrap=19,
        seed=protocol.training_seed,scenarios=protocol.scenarios,inference_spec="selected_calibrated")
    development,inference,_,winner,weights,ranking,models,policy,_=prepare_replication(config,scenario_name,0)
    policy_rows,selection_rows=sequential_development_split(development)
    specs,assignment_report=select_assignment_specifications(policy_rows)
    selected,selection=select_sequential_specification(selection_rows,policy,
        policy_patient_ids=[p.patient_index for p in policy_rows],mode="stable",assignment_specs=specs)
    assignment=None
    failure=None
    try:
        assignment=tuple(fit_assignment(inference,j,specs[j]) for j in (0,1))
        model=fit_policy_evaluation(inference,policy,[p.patient_index for p in development],
                                    inference_spec=selected,assignment_specs=specs)
    except (ValueError,ArithmeticError) as error:
        model=None
        failure=str(error)
    design=model.design if model else InferenceDesign.fit([replace(p,stages=(p.stages[0],)) for p in inference],"linear_modifier")
    return dict(policy=policy,model=model,assignment=assignment,design=design,metadata=dict(
        policy_fingerprint=policy.fingerprint,selected_policy=winner,selected_inference_spec=selected,
        assignment_specifications=[asdict(s) for s in specs],assignment_selection=assignment_report,
        inference_selection=selection,model_failure=failure,
        development_ids=sorted(p.patient_index for p in development),inference_ids=sorted(p.patient_index for p in inference),
        support_passed=ranking[winner]['selection_support_passed'] and assignment_report['support_passed'] and selection['selection_support_passed']))


def _oracle_total(scenario,policy,features,action):
    value=scenario.reward(features,action)
    for noise,probability in TRANSITIONS:
        h=scenario.transition(features,action,noise)
        value+=probability*scenario.reward(h,policy(h,1))
    return value


def _sizing_replication(task):
    protocol,scenario_name,index,pilot=task
    scenario=Scenario(scenario_name)
    policy,model,design=pilot['policy'],pilot['model'],pilot['design']
    profile_rows=[(n,x) for n,x,j in probes() if j==0]
    menus={n:feasible_actions(x,0) for n,x in profile_rows}
    pairs=sum(len(m)*(len(m)-1)//2 for m in menus.values())
    groups={c:{n:{a:[] for a in menu} for n,menu in menus.items()} for c in CONTROLS}
    failures={c:{n:None for n in menus} for c in CONTROLS}
    nearby={n:0 for n in menus}
    if model is None:
        failures['fitted_agent']={n:pilot['metadata']['model_failure'] for n in menus}
    results={}
    # Generate once: each prespecified size is a nested prefix, not a favorable
    # independently redrawn cohort selected after its audit result was seen.
    cohort=scenario.cohort(max(protocol.sizes),protocol.audit_seed+index*100003)
    for position,p in enumerate(cohort,1):
        p=replace(p,patient_index=10000000+index*1000000+position-1)
        if p.patient_index < protocol.training_patients:
            raise ValueError('Audit identities overlap pilot training')
        names=[n for n,x in profile_rows if in_profile_neighborhood(design,p.stages[0].features,x)]
        if names:
            first,last=p.stages
            chosen=policy(last.features,1)
            true0=scenario.probabilities(first.features,0)
            true1=scenario.probabilities(last.features,1)
            oracle_failure=any(true0[a]<SUPPORT_FLOOR for a in feasible_actions(first.features,0)) or true1[chosen]<SUPPORT_FLOOR
            oracle_residual=None
            if not oracle_failure:
                z=first.outcome+scenario.reward(last.features,chosen)+(last.arm==chosen)/true1[chosen]*(last.outcome-scenario.reward(last.features,last.arm))
                oracle_residual=(z-_oracle_total(scenario,policy,first.features,first.arm))/2
            estimated_failure,estimated_residual,estimated0=True,None,None
            if model is not None:
                estimated0=raw_probabilities(pilot['assignment'][0],first.features,0)
                estimated1=raw_probabilities(pilot['assignment'][1],last.features,1)
                estimated_failure=any(estimated0[a]<SUPPORT_FLOOR for a in feasible_actions(first.features,0)) or estimated1[chosen]<SUPPORT_FLOOR
                if not estimated_failure:
                    q=model.values(last.features,1)
                    z=first.outcome+q[chosen]+(last.arm==chosen)/estimated1[chosen]*(last.outcome-q[last.arm])
                    estimated_residual=(z-model.values(first.features,0)[first.arm])/2
            for name in names:
                nearby[name]+=1
                for control in CONTROLS:
                    if failures[control][name] is not None:
                        continue
                    failed=estimated_failure if control=='fitted_agent' else oracle_failure
                    if failed:
                        failures[control][name]='Unsupported raw propensity in neighborhood'
                        continue
                    residual=estimated_residual if control=='fitted_agent' else oracle_residual
                    if control=='biased_oracle_control':
                        residual-=protocol.bias_per_visit*(first.arm==B)
                    weight=1/(estimated0[first.arm] if control=='fitted_agent' else true0[first.arm])
                    groups[control][name][first.arm].append((weight,residual))
        if position in protocol.sizes:
            results[str(position)]={c:{n:summarize_profile_groups(groups[c][n],nearby[n],failures[c][n],menus[n],pairs)
                                      for n in menus} for c in CONTROLS}
    return dict(replication=index,seed=protocol.audit_seed+index*100003,
        audit_id_range=[10000000+index*1000000,10000000+index*1000000+max(protocol.sizes)-1],sizes=results)


def summarize_sizes(rows,protocol):
    result={}
    selected=None
    for n in protocol.sizes:
        cells=[r['sizes'][str(n)] for r in rows]
        power=wilson(sum(all(p['passed'] for p in c['correct_oracle_control'].values()) for c in cells),len(cells))
        false_pass=wilson(sum(any(p['passed'] for p in c['biased_oracle_control'].values()) for c in cells),len(cells))
        adequate=power['interval'][0]>=protocol.desired_power and false_pass['interval'][1]<=protocol.maximum_false_pass
        if adequate and selected is None:
            selected=n
        controls={}
        for control in CONTROLS:
            profiles={}
            for name in cells[0][control]:
                observations=[c[control][name] for c in cells]
                widths=[hi-lo for p in observations for lo,hi in [q['interval'] for q in p['contrasts']]]
                profiles[name]=dict(pass_rate=wilson(sum(p['passed'] for p in observations),len(cells)),
                    status_counts={s:sum(p['status']==s for p in observations) for s in ('passed','unsupported','inconclusive','detected_bias')},
                    minimum_dose_count=statistics.median(min(a['count'] for a in p['actions'].values()) for p in observations),
                    median_minimum_dose_ess=statistics.median(min(a['ess'] for a in p['actions'].values()) for p in observations),
                    median_interval_width=statistics.median(widths) if widths else None)
            controls[control]=profiles
        result[str(n)]=dict(correct_control_family_power=power,biased_control_any_false_pass=false_pass,
            satisfies_planning_criteria=adequate,controls=controls)
    return dict(selected_audit_size=selected,sizes=result,
                interpretation='Conditional simulation planning only; no finite tested size adequate' if selected is None else
                'Smallest tested control-qualified size, not a validated real-cohort requirement')


def run_sizing(protocol,output,workers=2,progress=None):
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
            pilot=fit_pilot(protocol,scenario)
            rows=[]
            if progress: progress(f'{scenario}: pilot frozen; sizing independent audits')
            for row in pool.map(_sizing_replication,[(protocol,scenario,i,pilot) for i in range(protocol.replications)]):
                rows.append(row)
                if progress and len(rows)%5==0: progress(f'{scenario}: {len(rows)}/{protocol.replications} audit cohorts')
            report['scenarios'][scenario]=dict(pilot=pilot['metadata'],replications=rows,summary=summarize_sizes(rows,protocol))
            paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    report['status']='completed_prospective_sizing_diagnostic'
    paths[1].write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    table=[]
    for scenario,cell in report['scenarios'].items():
        for size,summary in cell['summary']['sizes'].items():
            power=summary['correct_control_family_power']; error=summary['biased_control_any_false_pass']
            table.append(f'<tr><td>{scenario}</td><td>{size}</td><td>{power["events"]}/{power["n"]}; {power["interval"]}</td>'
                         f'<td>{error["events"]}/{error["n"]}; {error["interval"]}</td><td>{summary["satisfies_planning_criteria"]}</td></tr>')
    body='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Prospective profile-audit sizing</title><style>body{max-width:1200px;margin:40px auto;font:16px/1.6 system-ui;padding:0 20px}td,th{border:1px solid #ccd;padding:8px}table{border-collapse:collapse}pre{white-space:pre-wrap;overflow-wrap:anywhere}aside{background:#fff2d7;padding:15px}</style><h1>Prospective independent profile-audit sizing</h1><aside>Simulation planning only. Oracle controls are deliberately separate from fitted-agent estimation. No clinical authorization.</aside><p>Forty independent audits per scenario, nested sample-size prefixes, one frozen training pilot. A selected size must meet both prespecified power and false-pass criteria. Pointwise Monte Carlo intervals do not provide simultaneous confirmation after grid selection.</p><table><tr><th>Scenario</th><th>Audit N</th><th>Correct-control family power; MC interval</th><th>Any biased-profile false pass; MC interval</th><th>Meets criteria</th></tr>'''
    body+=''.join(table)+'</table><h2>Full summaries</h2><pre>'+html.escape(json.dumps({s:c['summary'] for s,c in report['scenarios'].items()},indent=2))+'</pre><h2>Prespecified protocol</h2><pre>'+html.escape(json.dumps(manifest,indent=2))+'</pre></html>'
    path.write_text(body,encoding='utf-8')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='artifacts/profile_audit_sizing.html')
    parser.add_argument('--workers',type=int,default=2)
    args=parser.parse_args()
    run_sizing(AuditSizingProtocol(),args.output,args.workers,progress=lambda s:print(s,flush=True))


if __name__=='__main__':
    main()
