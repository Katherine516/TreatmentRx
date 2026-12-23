"""The parameters MSK-CHORD cannot identify: declared here, sourced where a source exists, and swept.

MSK-CHORD records what was given and when. It does not record what a physician
recommended, whether the patient agreed, prescriptions that were never started,
or what a gap off therapy did to survival. Each of those enters as an explicit
parameter with a default and a sweep. None is fitted, and no result may be read
as if one had been.

Sources (published figures that inform the ranges; none is from this population):

- Advice declined. In the National Cancer Database 9.6% of breast cancer patients
  offered chemotherapy declined it (Freeman et al., JAMA Oncology 2024, PMID
  38722630). Declining was more common in older patients and hormone-receptor-
  positive disease. RHO_DEFAULT = 0.9 follows that figure. The sweep goes far
  lower because advice from a decision-support agent that differs from what the
  patient would otherwise receive need not be accepted at the rate of an ordinary
  oncologist recommendation.
- Never started. 13% of oral anticancer prescriptions at one academic centre
  were never received (Doshi et al., JAMA Network Open 2022, PMID 36227596);
  about 4% in a single-centre in-house specialty pharmacy after chart review
  (PMID 35065885). PI_DEFAULT = 0.05; sweep 0, 0.05, 0.13.
- Persistence and adherence. Real-world non-adherence to CDK4/6 inhibitors by
  proportion of days covered was 12.8-14.7% (Turcu-Stiolica et al., Frontiers in
  Pharmacology 2024, doi 10.3389/fphar.2024.1345482). In adjuvant endocrine
  therapy only 49% completed the course on schedule (Hershman et al., J Clin
  Oncol 2010, PMID 20585090). These are why the population persistence scale is
  swept above the MSK-CHORD level: a tertiary centre's records are a favourable
  population.
- Harm while off therapy. In the same adjuvant cohort, early discontinuation (HR
  1.26) and non-adherence (HR 1.49) predicted all-cause mortality (Hershman et
  al., Breast Cancer Res Treat 2011, doi 10.1007/s10549-010-1132-4). That is an
  association over a whole course in early disease, not a hazard ratio for a
  month off therapy in metastatic disease. THETA_DEFAULT = log 1.5 borrows its
  magnitude and nothing else; sweep log 1, 1.25, 1.5, 2.
- Advice-discordant persistence (KAPPA). No source. A patient who accepted an
  arm usual care would not have given them is assumed to pause, stop early,
  switch or miss follow-up at KAPPA times the fitted rate. Default 1; sweep to 3.
"""
from __future__ import annotations

import math

RHO_DEFAULT = 0.9
PI_DEFAULT = 0.05
THETA_DEFAULT = math.log(1.5)
KAPPA_DEFAULT = 1.0
SCALE_OBSERVED = 1.0

RHO_SWEEP = (1.0, 0.9, 0.75, 0.5, 0.25, 0.0)
PI_SWEEP = (0.0, 0.05, 0.13)
THETA_SWEEP = (0.0, math.log(1.25), math.log(1.5), math.log(2.0))
KAPPA_SWEEP = (1.0, 1.5, 2.0, 3.0)
# Population persistence: deviation hazards multiplied by this in both the training data and deployment.
# 0 = nobody deviates (the per-protocol world), 1 = the MSK-CHORD rates, 2 and 4 = less persistent populations.
SCALE_SWEEP = (0.0, 1.0, 2.0, 4.0)


def label(theta=None, scale=None, rho=None, pi=None, kappa=None):
    parts = []
    if theta is not None:
        parts.append("HR off {:.2f}".format(math.exp(theta)))
    if scale is not None:
        parts.append("persistence scale {:g}".format(scale))
    if rho is not None:
        parts.append("rho {:g}".format(rho))
    if pi is not None:
        parts.append("never-start {:g}".format(pi))
    if kappa is not None:
        parts.append("kappa {:g}".format(kappa))
    return ", ".join(parts)
