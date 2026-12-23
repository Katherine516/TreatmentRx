# TreatmentRx discussion outline — English / 中文

**Review date / 审阅日期:** October 23, 2026 / 2026年10月23日。
**Repository snapshot / 仓库快照:** `9757b81`。
**Audience / 讨论对象:** PI, biostatistics professor, breast oncologist and data custodian / 项目负责人、生物统计教授、乳腺肿瘤医生和数据负责人。
**Companion / 配套文件:** [English version / 英文版](TREATMENTRX_DISCUSSION_OUTLINE_EN_20261023.md)。

This outline uses inspected code, protocols and stored results; it separates implementation, simulation evidence, draft designs and open decisions. / 本提纲依据实际代码、protocol 和已保存结果，区分已实现功能、模拟证据、草案及待决事项。本次没有重新运行已完成的研究。

## 1. Opening and research question / 开场与研究问题

**Suggested opening / 建议开场：**

> TreatmentRx is a research framework for sequential treatment-policy learning and evaluation. We ask when sharing treatment-effect parameters across decision stages improves reliability under patient heterogeneity, model misspecification and population change. We also study whether a learned combination of complementary algorithms improves policy value. Breast cancer is the intended clinical application; its workflow remains closed pending scientific, data and implementation requirements.
>
> TreatmentRx 是用于学习和评价序贯治疗策略的研究框架。核心问题是：面对患者异质性、模型设定错误和人群变化，跨决策阶段共享治疗效应参数何时更可靠？我们也研究通过数据学习多个互补算法的组合权重，能否提高策略价值。乳腺癌是目标临床应用，但目前仍因科学问题、数据和实现要求未满足而关闭该工作流。

- **Architecture implemented; clinical content incomplete.** The six-layer reference runs for legacy RA. / **六层架构已实现，乳腺癌临床内容尚不完整。** 可执行的患者级参考流程仍是显式启用的旧 RA 流程。
- **Breast is the only default registered disease**, since October 22, with `target_closed`. / 自10月22日起，**默认 registry 只有 breast cancer**，但登记不等于可以评分。
- **17 open gates:** 12 clinical decisions, three reviewer records, approval authenticity and missing breast workflow implementation. / **17项未关闭要求：**12项临床决策、3类审阅记录、审批真实性核验，以及乳腺癌工作流实现缺失。
- New work includes the pooling dial, mechanism probe, headroom screen and completed learned Stack-11 study. / 新增工作包括共享强度研究、机制探查、组合潜力研究，以及已完成的 Stack-11 权重学习研究。
- No eligible longitudinal breast treatment cohort has been integrated. No validated breast recommendation, autonomous prescribing, online learning or LLM decision agent exists. / 尚未接入符合研究要求的纵向乳腺癌治疗队列；没有经过临床验证的乳腺癌推荐、自动处方、在线学习或 LLM 决策 agent。

**Discussion prompt / 讨论问题:** Which claim leads the paper: sharing reliability, ensemble learning, or separate papers with distinct primary claims? / 论文的首要问题是共享参数的可靠性、集成学习，还是分别形成两篇主张明确的论文？

## 2. Current architecture / 当前架构

```text
PATIENT INTERFACE / 患者接口
FHIR-style Bundle / PatientRecord
  -> Parse + disease resolution / 解析与疾病识别
  -> Readiness / 就绪检查
       Default breast: stop with open gates / 默认乳腺癌：列出未满足要求并停止
       Explicit legacy RA: six-layer reference / 显式旧RA：进入六层参考流程

L1 Data / 数据 -> L2 Estimation / 估计 -> Preliminary feasibility / 初步可行性
 -> L3 Decision / 统计决策 -> L4 Safety / 安全规则
 -> L5 Explanation / 解释 -> L6 Feedback / 反馈
 -> Recommendation + provenance / 输出与溯源

OFFLINE RESEARCH / 离线研究
Protocol + simulator / 方案与模拟器
 -> Observed histories / 可观测轨迹 -> Fitting + CV + selection / 拟合与选择
 -> Frozen or refitted policy / 冻结或全样本重拟合的策略
 -> Independent evaluation / 独立评价 -> Records + summaries / 记录与汇总
    Simulator truth is evaluation-only / 模拟真值仅用于评价与参考计算

BREAST APPLICATION / 乳腺癌应用
SEER / TCGA context + GENIE / MSK dictionaries / 背景数据与字段字典
 -> Clinical target + feasibility / 临床目标与数据可行性
 -> Breast history / endpoint / action adapters [missing] / 适配器尚缺
 -> Reviewed breast workflow [unavailable] / 已审阅的乳腺癌工作流尚不存在
```

The orchestrator sequences calls and HTTP supplies transport; layer modules own the logic. / Orchestrator 负责调用顺序，HTTP 负责传输，各层拥有各自逻辑。

Research modules are separate from serving. The proposed seven simulator responsibilities are not seven operational agents. / 研究模块独立于患者服务；拟议的七项模拟器职责不是额外七个临床 agent。

Contracts / 数据对象链：`PatientRecord` / `StageRecord` -> `PatientState` -> `RegimeEstimate` -> `Decision` -> `SafeDecision` -> `Recommendation` -> `FeedbackReceipt`。

## 3. State of every layer / 各层现状

| Component / 组件 | Implemented / 已实现 | Missing or limited / 缺失或局限 | Discussion / 需讨论 |
| --- | --- | --- | --- |
| Registry + orchestrator / 注册与编排 | Breast-only closed default; live gates; explicit `legacy_ra()` / `serve --legacy-ra`. / 默认仅乳腺癌且关闭，实时读取要求；旧RA显式启用。 | Breast has no action menu, estimand, model, safety catalog or workflow factory. Parsing can occur before rejection. / 乳腺癌没有治疗菜单、estimand、模型、安全库或工作流实现；拒绝前可能已解析输入。 | Requirements for research-only opening. / 开启研究工作流需要哪些证据与实现？ |
| **L1 Data / 数据与历史** | Limited FHIR, RA contract, stage building, availability timing, leakage checks, event annotations; separate breast structural checker. / 有限FHIR、RA数据契约、阶段构建、结果可用时间、防泄漏和事件标注；另有乳腺癌结构检查器。 | No GENIE/MSK patient-data adapter, reviewed breast line builder or accepted cohort. / 无患者数据适配器、已审阅的乳腺癌线次构建器或合格队列。 | Population, time zero, available history and clock rules. / 人群、时间零点、允许使用的历史信息和时间原点。 |
| **L2 Estimation / 估计** | Legacy Q-Pooled; dWOLS combined only at compatible terminal target. Offline pooling dial and 11 learners. / 旧流程用Q-Pooled，dWOLS仅在末阶段目标兼容时组合；离线已有共享强度选择与11个学习器。 | No breast-trained model; fictional endpoints and mostly known randomization; survival modules not integrated for breast. / 无乳腺癌训练模型；终点虚构、主要使用已知随机赋值；生存模块未接入乳腺癌。 | Main model comparison, endpoint and continuation/nuisance validation. / 主模型比较、终点及继续价值和辅助模型验证。 |
| **L3 Decision / 决策与不确定性** | Legacy `PolicyScoreEnsemble`, simultaneous comparisons, candidate set and threshold; offline CV selection, stacking and voting. / 旧流程有启发式组合、同时比较、候选集合和阈值；离线有CV选择、stacking及voting。 | Heuristic weights are not Bayesian posterior probabilities. Stack-11 gate failed; selected CV intervals are not clinically calibrated. / 权重不是贝叶斯后验；Stack-11总体检验未通过；选择后CV区间未获临床校准。 | Comparator, loss margin, interval target, multiplicity and abstention. / 对照、损失界值、区间目标、多重性及是否允许拒绝推荐。 |
| **L4 Safety / 安全与可行性** | Legacy drug/dose/route filters, freshness, contraindications and block/review rules. / 旧RA有药物—剂量—途径过滤、时效、禁忌及阻断/复核规则。 | No oncology safety library, toxicity endpoint or dose-response evidence. / 无肿瘤安全库、毒性终点或剂量效应证据；RA规则不能直接用于乳腺癌。 | Feasible regimens, required labs, toxicity handling and fallback. / 可行方案、必要检查、毒性处理及医生接管策略。 |
| **L5 Explanation / 解释与记忆** | Deterministic clinician/patient text, prototype retrieval, episodic memory; numerical outputs protected. / 模板化医生与患者文本、原型检索和情节记忆；数值输出受保护。 | No LLM/planning agents, verified oncology evidence library or complete permission-controlled profile. / 无LLM或独立规划agent、已核验的肿瘤证据库、完整权限化画像。 | Evidence provenance and optional presentation-only persona work. / 证据来源和可选的仅影响表达的persona。 |
| **L6 Feedback / 反馈与评价** | Audit, action-policy and human–agent tracks; study records, overrides, validation ladder; no automatic retraining. / 分开记录审计、策略及人机系统；有研究结果、override及验证阶梯；不自动再训练。 | In-memory records, no real-world outcome loop or prospective validation. / 主要是内存记录，缺真实结局闭环和前瞻性验证。 | Actual action/outcome collection and update rules. / 收集实际治疗与结局，规定更新及独立评价方式。 |
| Simulator / population / 模拟与人群 | Exact sharing references, terminal particle evaluation, seeded demographics and fictional one-decision breast fixture. / 精确共享研究参考值、粒子评价、独立随机流人口模块和单阶段乳腺癌虚构fixture。 | Mechanistic breast simulator is a draft; general early-stage conditional precision remains unresolved. / 乳腺癌机制模拟器仍是草案；一般早期阶段条件参考值精度仍未解决。 | Is mechanistic simulation necessary for paper one? / 第一篇论文是否需要复杂机制模拟器？ |

## 4. Workflows to explain / 需要讲清的工作流程

### A. Patient request / 患者请求

1. Parse and identify disease. / 解析记录并识别疾病。
2. Default breast route lists open gates and stops before scoring. / 默认乳腺癌入口列出缺项，在评分前停止。
3. Explicit legacy RA runs history validation -> compatible estimation -> feasible alternatives -> statistical decision -> safety -> explanation -> feedback. / 显式旧RA执行历史验证、目标兼容的估计、可行方案筛选、统计决策、安全检查、解释和反馈。
4. Only `RECOMMEND` publishes a treatment. Diagnostic top scores are not recommendations; feedback does not refit automatically. / 仅`RECOMMEND`发布治疗建议；诊断性最高分不是推荐；反馈不触发自动重拟合。

### B. Sharing study / 参数共享研究

1. Generate four-decision cohorts varying `kappa`, omitted interaction and N. / 改变即时效应的阶段差异、遗漏交互项和样本量，生成四决策轨迹。
2. Fit the same Y basis with nine penalties `{0.1, 1, 3, 10, 30, 100, 300, 1000, 3000}` plus the shared endpoint; backward stage-specific Q is a separate comparator. / 固定Y特征基，比较九档惩罚和完全共享模型；反向递推分阶段Q单独作为对照。
3. Select by five-fold patient-level sequential value scores: primary CV argmax, secondary one-SE. / 用患者级五折序贯价值评分选择，主方法为CV argmax，one-SE为次要方法。
4. Use exact finite-state recursion for fitted policy values and a specified shifted baseline population. / 通过精确有限状态递推评价拟合策略及预设基线人群迁移；真值不参与可部署选择。
5. Report regret, gains, loss tails, selected penalties and descriptive CV coverage. / 报告regret、价值增益、损失尾部、所选惩罚及描述性的CV覆盖率。

### C. Learned Stack-11 / 学习权重的Stack-11

1. N=1,000; visits 0/6/12/18/24 months; four decisions, two actions, B24 benefit, known randomization, no death/censoring. / 每队列1,000人，五次观测、四次决策、两个动作，终点B24，已知随机赋值，无死亡/删失。
2. Eleven learners: stage/shared Q with X/Y; pooled Y; nonlinear Q; random forest; shared/pooled nonlinear Q; boosted Q; DR forest. / 11类候选包含不同特征集的共享/分阶段Q、部分共享、非线性、森林、boosting及DR森林。
3. Search 854 weight vectors using two repeats of five-fold patient-level CV. Stack uses weighted contrasts; vote uses action choices. / 两次五折CV搜索854个权重向量；stack保留治疗对比分值，vote使用动作选择。
4. Evaluate each candidate's full policy with fitted-Q evaluation plus sequential augmentation; refit all learners on N=1,000 and apply chosen weights, constant across stages in this study. / 候选完整策略通过FQE与序贯增广评分；全样本重拟合后使用已选权重，本研究权重跨阶段不变。
5. Evaluate on separate 8,000-particle assessment trees. Truth-selected reference weights use another selection tree. / 在独立8,000粒子评价树上评分；真值选择的参考组合使用另一棵选择树。

**Target interpretation / 目标解释：** Different learners can use different learned continuations at intermediate stages. Their contrasts may serve as features for constructing a policy whose complete B24 value is evaluated; the weighted sum is not automatically one causal treatment contrast with a valid CI. / 不同学习器在中间阶段可能使用不同的继续治疗策略。其对比分值可以用于构造策略，并评价该完整策略的B24价值，但加权和不自动成为具有有效置信区间的单一因果治疗效应。

## 5. Evidence and limitations / 研究证据与限制

| Study / 研究 | State / 状态 | Meaning / 含义 |
| --- | --- | --- |
| Sharing development / 共享开发研究 | 320/320; 20 per cell; zero reported failures; 4/8 predictions held. / 320个数据集完成，每格20次，报告零失败，4/8预测成立。 | Crossover depends on N; CV recovers 58–99% of the sharing-to-hindsight gap in stronger-heterogeneity cells. / 共享与分开估计的交叉点随N变化；较强异质性场景中CV恢复58–99%的可用差距。仍是开发证据。 |
| Mechanism probe / 机制探查 | 84 large-N fits + 480 fresh datasets; 6/6 predictions held. / 84次大样本拟合加480个新数据集，6/6预测成立。 | Omission can amplify sharing's cost structurally. N=40,000 is a large-sample approximation, not zero estimation error. / 遗漏效应可结构性放大共享代价；40,000样本不等于估计误差为零。 |
| Sharing confirmation / 共享确认研究 | 4,540 datasets / 24 cells frozen; not launched; expected output absent. / 已冻结4,540个数据集、24格，未启动，预定输出不存在。 | CV argmax and H3 tolerance 0.25 recorded; one small-N cell is a prespecified likely failure. / 主选择器和0.25损失频率界值已记录；有一格预期可能失败，应保留。 |
| Headroom screen / 组合潜力 | 160/160; simulator-chosen weights. / 160个完成，权重由真值选择。 | Stack-11 headroom 0.022–0.060 in four worlds; Vote-11 qualifies in three. / Stack-11在四场景有潜力，Vote-11也在三场景达标；不能笼统说所有投票都无潜力。 |
| Learned Stack-11 / 学习权重研究 | 1,680/1,680; zero fit failures; **4/8 rejected, overall gate failed**; 1/5 predictions held. / 全部完成，无拟合失败；**总体检验未通过**；仅1/5预测成立。 | Four mean gains, four non-inferiority failures; no universal or clinical claim. / 四场景有平均增益，四场景未证实非劣效；不支持普遍优越或临床效果。 |
| Breast fixture / 乳腺癌fixture | 80 fictional one-decision datasets; identical vote/single in 78/80. / 80个虚构单决策队列，78个投票与单模型相同。 | Engineering checks only; no multi-stage sharing or disease-efficacy evidence. / 仅验证工程边界，不能回答多阶段共享或乳腺癌疗效。 |

**Stack-11 results reconstructed from raw records / 从原始记录重建的结果：**

| World / 场景 | Gain vs hindsight-best fixed learner / 相对事后最佳固定学习器 | Gain vs CV-selected single / 相对CV所选单模型 | Prespecified result / 预设结果 |
| --- | ---: | ---: | --- |
| Complementary / 互补效应 | +0.02936 | +0.05321 | Superiority null rejected after Holm / Holm后拒绝优越性检验的零假设 |
| Region specialists / 局部人群专长 | +0.01807 | +0.03978 | Same / 同上 |
| Stage specialists / 阶段专长 | +0.00419 | +0.02116 | Same / 同上 |
| Nonlinear / 非线性 | +0.00371 | +0.01010 | Same / 同上 |
| Shared / 共享效应 | -0.01299 | +0.00212 | Non-inferiority not established / 未证实非劣效 |
| Delayed / 延迟效应 | -0.01082 | -0.00451 | Same / 同上 |
| Near ties / 接近平局 | -0.00860 | +0.00131 | Same / 同上 |
| Stage varying / 阶段变化 | -0.01596 | -0.00012 | Same / 同上 |

Units are fictional benefit. The hindsight comparator has the best mean across datasets in each world; it is not a per-patient oracle. CV-single contrasts are secondary. / 单位为虚构benefit；事后对照是在每个场景按平均评价值选出的学习器，不是患者级oracle；CV单模型比较是次要结果。

Failure to establish non-inferiority does not itself prove inferiority: the near-tie mean is within the 0.01 margin, but its test failed. / 未通过非劣效检验不等于证明更差；例如near-tie均值仍在0.01界内，但证据不足以通过检验。

### Interpretation issues to discuss / 需要澄清的解释问题

- **Numerical checks / 数值检查：** `numerical_pass=false`. `near_ties/68` exceeds the oracle check by +3.072 MCSE; `stage_varying/49` by -3.144 MCSE. All direct/vectorized checks pass. / 有2次超过3-MCSE检查，所有直接与向量化计算一致。大量随机检查中出现超界具有可能性，但需要记录处理方式，不能写成“所有数值检查通过”。
- **Loss tail / 损失尾部：** 11.9–27.6% of datasets lose more than 0.02 to the world's hindsight-best learner; selected CV scores are optimistic in every world. / 平均改善不等于损失风险较小，所有场景的所选CV分值均有平均乐观偏差。
- **Claim and testing / 论断与检验：** The stored calculation uses eight contrasts with retrospectively selected best-mean comparators. Review comparator selection and multiplicity before stating “better than every algorithm.” / 在宣称“优于每个算法”前，需要审阅事后选择对照及多重比较的处理。改变主对照需新protocol和新数据，不能改写已失败的结果。
- **Meaning of sharing / 共享含义：** `kappa=0` shares the immediate effect, not necessarily sequential Q contrasts. At `(x,y,state,prior)=(-1,-1,-1,0)`, exact contrasts are `[-0.399054, -0.403100, -0.415000, -0.450000]`. / κ=0只使即时效应跨阶段相同，继续治疗价值仍可导致Q对比不同；需要准确命名，或另设真正共享Q对比的控制场景。
- **Penalty scale / 惩罚尺度：** The fit uses unnormalized `X'X + penalty`; a fixed lambda becomes relatively weaker as N grows. Least pooled is not exactly unpenalized. / 现有损失未按样本量归一化，固定λ的相对惩罚会随N增长减弱；最少共享不等于完全无惩罚。建议后续敏感性研究。
- **Coverage / 覆盖率：** Selected-CV intervals are descriptive. RA frozen-policy results do not validate Stack-11 or breast intervals. / 选择后的CV区间仅用于描述，旧RA的冻结策略结果不能直接证明Stack-11或乳腺癌区间有效；可靠覆盖率仍是未完成的研究目标。
- **Documentation / 文档：** The historical architecture still says RA-only default and uses an older ensemble name; `CLAUDE.md` still lists learned Stack-11 as next. / 旧架构文档和部分状态说明已滞后，应以当前代码及结果为准。未发送的教授邮件中“任何数据驱动方法都无法通过事后最佳对照”的说法过于绝对。

## 6. Available and missing data / 现有与缺失数据

| Resource / 资源 | Available / 当前持有 | Missing / 仍缺或不能支持 |
| --- | --- | --- |
| Synthetic cohorts / 模拟队列 | Complete histories, known assignment and truth. / 完整轨迹、已知赋值与真值。 | Real breast biology, confounding, toxicity and efficacy. / 真实乳腺癌生物学、混杂、毒性和疗效。 |
| SEER breast / SEER乳腺癌 | Incident-population marginal summaries. / 新发病例边际分布。 | Decision-time joint distribution; unresolved subtype-table total blocks subtype sampling. / 治疗决策时的联合分布；亚型表总和差异未解决，不能用于亚型采样。 |
| TCGA-BRCA | Selected-cohort metadata, snapshot 1,098 cases. / 研究选样队列元数据，快照1,098例。 | Complete metastatic sequential treatment histories or US representativeness. / 完整转移性序贯治疗数据或美国人群代表性。 |
| GENIE BPC breast | Guide/synopsis audited; published 1,130 patients. / 已审阅指南和字段字典，发布队列1,130人。 | No patient cohort integrated; access, line construction, missingness/support unknown. No doses; supplied regimen PFS censors at next regimen. / 未接入患者队列；权限、线次、缺失及支持度待查；无实际剂量，方案PFS在下一方案处删失。 |
| MSK-CHORD | Twenty actual headers audited; dated ECOG/treatment/progression/marker schemas; original breast N=5,368. / 已审阅20个实际文件表头，含带时间的ECOG、治疗、进展及标志物；原报告乳腺癌5,368例。 | Eligible N unknown; no doses in inspected schema; sequencing time origin and retrospective summaries require handling. / 合格N未知；所查字段无剂量；需处理测序时间原点和含未来信息的汇总字段。 |
| Collaborator / trial / 合作方或试验 | No longitudinal extract supplied. / 尚无纵向数据提取。 | Dictionary, aggregate feasibility counts, appropriate records, clinical adjudication and access. / 字典、汇总可行性计数、患者数据、临床核验及访问条件。 |
| Mechanistic simulator / 机制模拟器 | Draft only. / 仅草案。 | Implementation, calibrated parameters and D1–D4. / 实现、校准参数及四项设计决策。 |
| PCPP / MatrAIx | Presentation-only proposal. / 仅表达层的方案。 | Evidence/permission lifecycle and validated probabilities; optional for paper one. / 证据及权限生命周期未实现，不能生成临床概率；第一篇方法论文不依赖它。 |

The 18 brain/CNS files and cleanup archive were permanently deleted; breast resources and historical studies remain. / 18个脑/CNS文件及清理归档已永久删除，乳腺癌资源与历史研究保留。

Demographics cannot supply treatment effects. MSK contributes to GENIE, so independent validation requires checking patient overlap. / 人口分布不能提供治疗效应；MSK参与GENIE，不能未经重叠核查就作为相互独立的验证队列。

**Minimum collaborator request / 向合作方索取的最小信息：**

- Patient ID, site/calendar period, eligibility, diagnosis/metastasis dates, de novo/recurrent setting and adjudicated line. / 患者ID、机构和年代、入组条件、诊断及转移日期、初诊/复发转移和核验线次。
- Receptor/biomarker results with specimen, measurement and availability times; previous treatments and responses. / ER/PR/HER2及选定标志物，附取样、检测和可用时间；既往治疗与反应。
- Regimen components, starts/stops, intended/received exposure and change reasons; doses/units/routes/schedules if dose optimization is retained. / 方案组成、起止、计划和实际暴露、换药与停药原因；若研究剂量则还需剂量、单位、途径及周期。
- Predecision burden, sites, ECOG, organ function/comorbidity and treatment-choice reasons. / 决策前疾病负担、转移部位、ECOG、器官功能/合并症及选择治疗的原因。
- Dated progression/response, death, last known alive, contacts, toxicity and observation gaps; adjudication and missingness definitions. / 带时间的进展、反应、死亡、末次存活、随访、毒性和观察空档，以及结局核验和缺失定义。
- Unique-patient counts by decision/action/history, later-stage retention, events, missingness/freshness, cross-source overlap and proposed partitions. / 按决策—动作—历史分层的独立患者数、后续阶段留存、事件、缺失/时效、跨源重叠和拟议划分。总N不足以判断能否研究。

## 7. Decisions required / 需要形成结论的事项

### Research / 方法研究

| ID / priority | Decision / 决策 | Current position / 当前建议 | Owner / 负责人 |
| --- | --- | --- | --- |
| R1 / P0 | Primary paper / 主论文 | Sharing reliability first; ensemble as separate aim/paper, subject to explicit choice. / 建议共享可靠性为主，集成作为独立目标或论文；需明确排序。 | PI + professor / PI与教授 |
| R2 / P0 | Comparator and gate / 对照与标准 | Choose fixed, CV-selected or hindsight-best comparator; retain all references and the failed completed gate. / 明确固定、CV所选或事后最佳对照；保留所有参考及已失败的预设结果。 | Professor / 教授 |
| R3 / P0 | Stability and safety / 稳定性与安全 | Mean-loss and loss-frequency tolerances; clinical toxicity is separate. Sharing margins already recorded. / 确定均值损失和损失频率界值；毒性另行定义，共享确认研究界值已记录。 | Professor; oncologist for clinical margins / 教授及临床界值的医生 |
| R4 / P0 | Interval target / 区间目标 | Frozen learned-policy values and paired differences on independent audit patients first. / 优先研究冻结拟合策略价值与差值的独立审计区间，明确失败、宽度和覆盖率。 | Professor / 教授 |
| R5 / P1 | Confirmation / 确认研究 | Sharing confirmation frozen, unlaunched; discuss launch and interpretation caveats. / 共享确认研究已冻结未启动；讨论启动和解释问题，变更方法需新版本及随机种子。 | PI + professor / PI与教授 |
| R6 / P1 | New patients / 新患者 | Existing study tests one baseline shift; decide same-population, mechanism-shift and refit studies separately. / 现有仅一种基线分布迁移；同人群外测、机制迁移和更新重拟合需分别规定。 | Professor / 教授 |

### All twelve clinical decisions / 全部12项临床待决事项

| ID | Item / 事项 | Owner / 主要负责人 |
| --- | --- | --- |
| C1 | Population and eligibility; HR+/HER2-negative metastatic is provisional. / 人群与入组；HR+/HER2阴性转移性只是候选。 | Oncologist + professor / 医生与教授 |
| C2 | Line transition; availability of at least two decisions. / 线次转换及能否支持至少两个决策。 | Oncologist / 医生 |
| C3 | Time zero and assignment window. / 时间零点及赋值窗口。 | Oncologist + professor / 医生与教授 |
| C4 | Action catalog/reference; regimen-only versus doses. / 动作目录和参考治疗；仅方案还是包括剂量。 | Oncologist / 医生 |
| C5 | Endpoint, direction and horizon. / 终点、方向及时间范围。 | Oncologist + professor / 医生与教授 |
| C6 | Progression, death, switching and other intercurrent events. / 进展、死亡、换药等伴发事件处理。 | Oncologist + professor / 医生与教授 |
| C7 | Confounding and observation model. / 混杂及观察/缺失模型。 | Professor + custodian / 教授与数据负责人 |
| C8 | Safety and measurement freshness. / 安全标准及检查时效。 | Oncologist / 医生 |
| C9 | Comparator and loss tolerance. / 主对照及可接受损失。 | Professor + oncologist / 教授与医生 |
| C10 | Sample size and stage/action/history support. / 样本量及各阶段动作历史的支持度。 | Professor + custodian / 教授与数据负责人 |
| C11 | Source and access. / 数据来源与访问。 | Custodian + PI / 数据负责人及PI |
| C12 | Development, selection, audit and final partitions. / 开发、选择、审计和最终评价划分。 | Professor / 教授 |

Three reviews, authenticity verification and the missing workflow implementation are additional requirements. Completing the form alone cannot open scoring. / 还需三类审阅、真实性核验和工作流实现；填完表格本身不能使评分就绪。

**Virtual-population D1–D4 / 虚拟人群四项设计决策：** fictional or named/calibrated actions; regimen-line or cycle decisions; allowed dependencies; endpoint/horizon and toxicity handling. / 虚构或具名且校准的动作、线次或周期级决策、可用软件依赖、终点/范围与毒性处理。这四项不替代C1–C12；除非机制模拟成为主要目标，否则建议后置。

## 8. Priority order and meeting outputs / 优先级与会议产出

1. **P0 — Scientific claim and wording / 科学主张与表述。** Record R1–R4. Retain the failed Stack-11 gate, two numerical flags and clinical closure. Write an objective results report now. / 明确R1–R4，保留失败检验、数值标记及临床关闭状态；事实结果报告无需等待选定偏好的解释。
2. **P0 — Breast feasibility / 乳腺癌可行性。** Obtain dictionaries and aggregate eligibility/support counts; identify one defensible decision and whether a second is possible. / 获取字典与汇总计数，确定一个合理决策点并核实第二阶段可能性。
3. **P1 — Selected methods study / 选定的方法研究。** Decide whether to launch sharing confirmation; plan independent-audit coverage and targeted robustness. / 决定是否启动共享确认研究，规划独立审计覆盖率及针对性稳健性评价。
4. **P1 — Simulation interpretation / 模拟解释。** Review Q-sharing, penalty normalization, continuation targets and numerical warnings through explicit follow-ups. / 通过明确的后续分析或修订处理Q共享、惩罚归一化、继续策略目标及数值警告。
5. **P2 — Breast adapters / 乳腺癌适配。** After target and data are known, implement history, endpoint, actions and safety for retrospective research. / 在临床目标与数据明确后实现历史、终点、动作和安全适配，先开展可审计的回顾性研究。
6. **P3 — Mechanistic simulation and communication / 机制模拟与沟通。** Keep simulated truth, observed history and communication profiles distinct. / 保持真值、可观测历史和沟通画像的边界。

**Suggested 60-minute agenda / 建议60分钟议程：** current state 5; architecture/workflows 10; evidence 15; clinical/data feasibility 15; decisions/owners 10; deliverables 5 minutes. / 现状5分钟、架构流程10分钟、研究证据15分钟、临床数据15分钟、决策责任人10分钟、交付项5分钟。

**Meeting outputs / 会议应产出：** one primary claim; comparator/margins; interval target; confirmation decision; named reviewers; concrete data request; dated action list. / 一个主研究主张、对照及界值、区间目标、确认研究决定、审阅人、具体数据请求和带日期的行动表。

No email was sent and no confirmation study was launched in this review. / 本次未发送邮件，也未启动确认研究。

## 9. Verification and sources / 核验与来源

- **12 targeted tests passed:** eight routing and four baseline/import tests. / **12项针对性测试通过：**8项路由、4项基线/导入测试。
- Stack-11 summary matches reconstruction from all 1,680 records, excluding runtime/worker annotations; sizing-input checks pass. / 除运行时和worker标注外，Stack-11汇总与1,680条记录重建一致；样本量规划输入检查通过。
- Live default capabilities show `can_score=false` and 17 gates. / 实际默认能力查询显示不可评分及17项未满足要求。
- No full regression rerun. The repository lists 1,586 tests; that is not a new pass result. / 未重跑全套回归；仓库列出的1,586项不是本次全套通过声明。

Sources / 来源：

- [Orchestrator / 编排](../src/treatmentrx/orchestrator/__init__.py), [registry / 注册](../src/treatmentrx/diseases.py), [historical architecture / 历史架构](TREATMENTRX_ARCHITECTURE_WORKFLOW_AND_PATIENT_SIMULATION.md).
- [Sharing protocol / 共享方案](TERMINAL_SHARING_PROTOCOL_20261021.md), [results / 结果](TERMINAL_SHARING_RESULTS_20261021.md), [probe / 探查](TERMINAL_SHARING_PROBE_RESULTS_20261021.md), [confirmation / 确认方案](TERMINAL_SHARING_CONFIRMATION_PROTOCOL_20261022.md), [manifest / 清单](results/terminal_sharing_confirmation_manifest.json).
- [Headroom / 潜力研究](TERMINAL_HEADROOM_RESULTS_20261022.md), [amendment / 修订](TERMINAL_HEADROOM_AMENDMENT_20261022.md), [Stack-11 protocol / 方案](TERMINAL_STACK_LEARNING_PROTOCOL_20261022.md), [stored summary / 汇总](../artifacts/terminal-stack-learning-v1/summary.json), [unsent professor draft / 未发送邮件](PROFESSOR_NOTE_STACK_RESULTS_20261022.md).
- [Clinical checklist / 临床待决项](../examples/breast_focus_protocol_v1.json), [field audit / 字段审计](BREAST_SOURCE_FIELD_AUDIT_20261020.md), [data feasibility / 数据可行性](BREAST_DATA_FEASIBILITY_20261020.md), [virtual-population draft / 虚拟人群草案](BREAST_VIRTUAL_POPULATION_PROTOCOL_20261021.md).
- Summary SHA-256 / 汇总校验：`2d55ea1f08a0b9cc8bfe07e8014fd3296d68770d5864525582eb14b127c39634`。
- Stored protocol SHA-256 / 保存方案校验：`20eeb05230cccf015668b65987fbde25f6b6832b767cb7283ef2f7a6f40ea66b`。
