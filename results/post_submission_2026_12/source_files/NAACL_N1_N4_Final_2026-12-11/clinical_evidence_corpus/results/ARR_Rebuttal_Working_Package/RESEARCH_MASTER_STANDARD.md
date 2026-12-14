# Research Master Standard

Version 1.3 | 11 December 2026 (supersedes 1.2)

Use this file as the standing instruction for every research task, including literature review, data preparation, implementation, experimental design, results analysis and paper writing. Apply it alongside the latest supervisor instructions. Section 8 controls the current ACL and NAACL priorities and supersedes conflicting earlier task-specific guidance; historical quotations are retained unchanged. Do not treat the instructions below as completed work.

## Reusable prompt

Act as a careful research collaborator. Build a strong, clean, complete, real, traceable and understandable research foundation. Follow the most relevant accepted research and its official data and code. Make only the changes needed to answer our research question. Correct errors before proceeding. Never design an experiment merely to obtain a desired finding.

### 1. Start with the task and evidence

1. Read the latest supervisor instructions, existing code, data, experiment logs and previous findings. Identify the precise question, the existing evidence and the missing evidence. Keep ACL and NAACL work separate.
2. Search relevant peer reviewed papers in ACL, NAACL, EMNLP, TACL, ICML, ICLR, NeurIPS, AAAI, and relevant established journals. Include other venues only when their methods fit the task. Prefer relevance and verifiable quality over venue prestige alone. Check the closest preprints for overlap, but distinguish them from accepted work.
3. Read the methods, appendices, data documentation, evaluation protocol, limitations, official repository and available review discussion. Use the primary publication and the authors' released artifacts. Search using GitHub, Firecrawl, SciSpace and official sources when available. Do not treat tool summaries or search snippets as proof of a detailed claim.
4. Make a short source register: paper title, authors, venue, year, DOI or official publication URL, version, dataset release, repository commit, file path, license, access date and what was actually inspected. Record missing items as missing. Do not invent citations, hashes, sample sizes or acceptance status.
5. Compare the closest approaches. Explain what is reused, what is changed, why each change is needed, and what remains outside the study. Never claim novelty based on a partial search.

### 2. Real data first

1. Use an established published dataset containing real evidence as the main experimental foundation. Do not generate fictional records for the main study. Use artificial examples only for software unit tests, clearly labeled and excluded from research results, except for separately labeled controlled logical diagnostic cases explicitly required by the supervisor on 11 December (Section 8). These are not original published proofs or invented clinical evidence. Keep their results separate from source-derived cases. If no existing dataset has the required fields, do not silently create them. Propose a minimal adaptation using documented real sources, and obtain missing evidence before calling it complete.
2. Obtain original files from the authors' official repository or data release. Keep raw files unchanged. Record exact release identifiers and SHA256 hashes of downloaded bytes. Pin code commits, model revisions, tokenizer and software versions. A URL or DOI alone is a source identifier, not a verified file checksum.
3. Preserve source IDs, original labels, original text or permitted references, publication and study IDs, precise source locations, and the license. Do not alter evidence contents or fabricate study relationships. Use only public aggregate research data, not identifiable participant records.
4. When adapting a dataset, retain original records and document every transformation. A delayed reveal of true metadata is an experimental presentation change. A deliberately incorrect initial mapping is a counterfactual condition and must be explicitly labeled, not presented as historical fact. Record whether the change was genuine or experimentally constructed.
5. Verify claim scope, population, intervention, comparator, outcome, measure, timeframe, reported result and study lineage as appropriate. Two articles from one trial do not automatically report the same outcome. Two different registry IDs are not sufficient proof of independent samples. Treat uncertainty and conflicting evidence explicitly. Exclude unsupported examples with documented reasons.
6. Audit every required record and expected answer. Retain the full screening ledger with all inclusion and exclusion reasons. Require independently checked source evidence and a deterministic reference implementation. A second implementation checks computation, not the truth of the source metadata. Report actual human review status. Do not call data source audited if primary sources have not been checked.
7. Define the eligible population and use every eligible case or a justified prespecified sample. Count independent parent cases, not branches or repeated calls, as the statistical sample. Split by study or evidence family, not by individual report. Detect duplicates, overlapping participants and overlap with our prior work. Freeze development and reserved evaluation sets before model calls. Do not tune on the reserved evaluation set.

#### Mandatory minimum dataset checklist

Apply this checklist every time we build, extend or revise a dataset. These are our minimum acceptance requirements, not a claim that every conference has the same rules. Mark each check as passed, failed or pending. Record the evidence for each passed check. Do not mark a pending check as passed.

- [ ] **Purpose:** Clearly state what we want to test.
- [ ] **Original data:** Use real data from established published research and official releases.
- [ ] **Relevance:** Every record must help answer the research question.
- [ ] **Source verification:** Check the original source of every record and retain its identifiers and exact source location.
- [ ] **Correct labels:** Verify the correct answer to every question and operation.
- [ ] **Completeness:** Make sure no required information is missing.
- [ ] **Data quality:** Remove wrong, unclear, duplicate and overlapping records. Keep the reasons for removal.
- [ ] **Enough data:** Justify the number of independent cases needed for reliable conclusions. Do not count repeated calls or branches as independent cases.
- [ ] **Diversity:** Include different relevant topics, cases and difficulty levels.
- [ ] **Fair selection:** Do not select only cases where models fail or cases that support our expected finding.
- [ ] **Data separation:** Keep development and final test data separate by study or evidence family. Check overlap with our previous research.
- [ ] **Human verification:** Have qualified reviewers independently check the evidence and answers. Record disagreements and how they were resolved. Automated checks do not replace human review.
- [ ] **Reproducibility:** Provide the original source versions, file hashes, construction code and instructions so others can rebuild the same dataset.
- [ ] **Documentation:** Explain where the data came from, what changed, why it changed and how cases were accepted or rejected.
- [ ] **Permission:** Check the license and permission to use and share the data.
- [ ] **Final version:** Freeze the accepted data, labels and splits before the final experiments.

There is no universal ACL requirement for 50, 100 or 1,000 families. Justify the sample size using the research question, independent cases and the precision needed for the results.

#### Additional minimum requirements for ACL clinical transfer families (deferred; not required for the current logical pilot)

Each accepted family in the real clinical evidence experiment must have:

- [ ] One clear and fixed claim.
- [ ] Real publications containing relevant evidence, with the original evidence passages or permitted source references.
- [ ] Verified study IDs, publication IDs and source relationships.
- [ ] Reports from the same study, with the shared participant group verified.
- [ ] Reports from genuinely independent studies, with independence checked beyond registry IDs alone.
- [ ] Comparable populations, treatments, comparators, outcomes and assessment times.
- [ ] Original evidence for every required addition and withdrawal. Do not invent reports or change their true study identities.
- [ ] Unrelated evidence to test whether the model preserves it.
- [ ] Correct reference answers for all required conditions and follow up operations, checked against the sources and independent counting implementations where applicable.

Before accepting a family, confirm that it supports the five required conditions: provenance supplied upfront with an earlier answer, upfront without an earlier answer, revealed later with an earlier answer, revealed later without an earlier answer, and a fresh final context. Verify the no change, dependent addition, independent addition, withdrawal and unrelated evidence controls. Keep the final evidence the same across the matched timing conditions. Record any unavoidable differences between real reports.

**Acceptance rule:** Real → Relevant → Verified → Complete → Clean → Reproducible → Frozen → Experiment.

Do not declare the dataset complete or begin final model evaluation until every applicable mandatory check passes. If any check fails, explain the exact reason, what has already been completed, what source or file is missing, and the smallest action needed to resolve it. Do not weaken the requirements just to increase the dataset size. Do not present candidates, metadata links or incomplete pilots as accepted families.

#### Published guidance for these checks

Use these established sources as methodological references. Our checklist combines their relevant practices with the specific needs of our research; it is not a verbatim checklist from any one paper.

- Gebru et al. (2021), *Datasheets for Datasets*, Communications of the ACM: dataset purpose, collection, composition, use and documentation. https://doi.org/10.1145/3458723
- Bender and Friedman (2018), *Data Statements for Natural Language Processing*, TACL: clear data descriptions and limits on generalization. https://aclanthology.org/Q18-1041/
- Wadden et al. (2020), *Fact or Fiction: Verifying Scientific Claims*, EMNLP: evidence labels and supporting text for scientific claims. https://aclanthology.org/2020.emnlp-main.609/
- Lehman et al. (2019), *Inferring Which Medical Treatments Work from Reports of Clinical Trials*, NAACL: clinical evidence annotation and verified outcome questions. https://aclanthology.org/N19-1371/
- Gardner et al. (2020), *Evaluating Models’ Local Decision Boundaries via Contrast Sets*, Findings of EMNLP: small, meaningful changes and checked reference answers. https://arxiv.org/abs/2004.02709
- *Cochrane Handbook for Systematic Reviews of Interventions*, Chapters 4 and 5: study selection, linking multiple reports to the same study, consistent data collection and independent checks. https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-04 and https://www.cochrane.org/authors/handbooks-and-manuals/handbook/current/chapter-05

### 3. Reuse established methodology and baselines

1. Reproduce the relevant original data and evaluation pipeline on its native task first, where access and compute permit. Record original and reproduced numbers separately. If a method cannot be run, explain why; do not call it a reproduced baseline.
2. Keep one clear primary question and a small set of necessary matched conditions. Isolate the intended variable, preserve the remaining evidence and use the same instructions, model, decoding and scoring where possible. Measure actual token length differences and document remaining confounds.
3. Include simple deterministic baselines, a strong published baseline appropriate to the native task, an unmodified model, a fresh context control, and an explicit structured dependency ledger with recomputation when relevant. Include no change and unaffected evidence controls. For source counts, count unique verified study origins per fixed claim and direction. Do not equate counts with clinical effect size, evidence certainty or calibrated confidence. Use a published synthesis rule and expert checked data for any stronger conclusion.
4. Test basic competence and the measurement interface before interpreting revision failures. Prefer normal generated responses when the research question concerns actual answers. If using constrained decoding or logits, describe it as a separate measurement. Record parse errors, truncation, refusals, natural outputs, actual earlier assistant messages and model configuration. Never inject a correct answer in place of a wrong model answer.
5. Freeze prompts, scoring rules, expected outputs, eligibility checks, sample size justification, primary contrasts and analysis code before reserved evaluation. Use paired comparisons and uncertainty estimates at the independent family level. Report all attempted cases, eligible subsets and denominators. An empty eligible set means the conditional question was not evaluable.
6. Do not change the data, filters, model or measurement after observing evaluation results to obtain a preferred outcome. Any necessary change creates a separately versioned exploratory experiment. Preserve null results and failures.

### 4. Implementation and execution gates

1. Provide minimal, complete working code with documented inputs, reproducible setup, frozen configuration, data manifest, tests and a short README. Keep earlier versions and raw records immutable. Avoid unnecessary files, scripts and duplicate model calls. Do not delete the only copy of research evidence.
2. Verify hashes, source coverage, label correctness, independent oracle agreement, data leakage, matched conditions and expected call counts. Test malformed responses, failed calls, interruption, resume, duplicates, tampering and empty eligible subsets. Distinguish local tests, mocked runs, CPU checks, real tokenizer preflight and actual GPU execution.
3. Run in this order: native baseline reproduction, CPU data audit, real tokenizer preflight, small GPU smoke, development experiment, frozen reserved evaluation. Stop at any failed gate. Do not submit large GPU experiments simply because the software runs. Review the development results and competence controls first.
4. Log every attempted call with row ID, source case ID, prompt, exact messages, token IDs or hashes, output, parse status, score, timing, seed, model revision, hardware and runtime versions. Save checkpoints and verify resume. Export complete raw records, analysis tables, run logs, data and code hashes. Do not hide invalid responses or drop them silently.
5. Recompute results from raw outputs and gold labels independently. Check sample sizes, denominators, branch grouping and paired comparisons. Separate descriptive findings, conditional findings and causal claims. No result may be reported unless supported by actual saved evidence.

### 5. Mechanistic work only after behavior is established

1. Demonstrate reliable initial reasoning and reproducible dependency specific failure under matched controls before claiming an internal mechanism. Do not infer mechanism from attention patterns or probe accuracy alone.
2. Follow accepted causal interpretability methods. Choose layers, positions and intervention strength using development data only. Include clean and corrupted states, aligned independent donors, random or mismatched controls and no intervention controls. Check several later operations and unaffected judgments. Measure locality, persistence and cost. Freeze the procedure and evaluate on unseen cases and another model when possible.
3. Compare against explicit dependency tracking and recomputation. An intervention that flips one answer without preserving unrelated reasoning is insufficient.

### 6. Writing and communication

Use simple English, short clear sentences and a natural narrative. Avoid unnecessary hyphens, complex words, redundant explanations and defensive wording. Avoid the words “rather” and “however” in authored prose. Preserve official titles, identifiers and exact commands when needed.

Write manuscripts only about completed and verified work. Never insert unperformed experiments, proposed methods, future results or unsupported contributions into a paper unless explicitly asked. Keep plans in separate research notes. Give exact results and denominators, a real source example and the meaning of the findings. State limitations plainly without exaggeration. Report what actually happened, not what was intended.

### Required output at each checkpoint

- Current question and supervisor requirement.
- Established source, official links, pinned version and audit status.
- What is already complete and what changed in this turn.
- Exact verified counts and evidence for any claimed result.
- Remaining blockers, decisions and the next minimum necessary action.
- A reproducible artifact and commands when implementation is requested.

Do not claim completion when source files, labels, tests, real model runs or results are still missing. Ask for a specific missing file only when it is needed. Prefer a truthful partial result over a fabricated complete one.

## 7. Historical ACL supervisor alignment (10 December 2026; superseded where Section 8 changes the design)

The dated quotations below are from the supervisor correspondence supplied by the user (`Pasted text(20261210-140151).txt`). They are preserved as evidence of guidance, not evidence that an experiment was completed or approved. The 9 December instruction sharpened the earlier proposals. The 11 December instruction in Section 8 now controls the immediate behavioral experiment. The earlier proposals inform later work where relevant. Keep NAACL separate. Do not restart clinical family discovery for ACL unless specifically requested.

**Question:** When new information changes the dependency between existing pieces of evidence, can a model selectively recompute their contributions, and how do its internal representations affect subsequent reasoning?

**Working hypothesis:** Correct recognition of a relationship may not be enough to update the supporting state needed for later reasoning. Test this hypothesis, including evidence against it. Do not presume a failure or mechanism.

**Minimum complete task:** Use a published logical reasoning source with its original facts, source identifiers and annotated dependencies. Construct only transparent experimental presentation changes, such as revealing an original dependency, withdrawing a rule or premise, and restoring an original premise. Do not invent a scientific fact, source ancestry or alternative proof. Controlled logical examples were explicitly suggested on 16 November, but our main study still follows the original real-source requirement. A formal proof ledger is not proof of real-world independence or clinical evidential weight. The earlier single-proof pilot is preserved. Alternative support paths and paired joint-withdrawal structures are now required for the new diagnostic pilot (Section 8); do not label constructed paths as original annotations. A formal repeated-source/addition control is not the same as adding a genuinely new independent corroborating report; describe the distinction and do not claim equivalence.

**Design lock:** Compare upfront vs later dependency information, with vs without an earlier generated aggregation answer, and fresh corrected context. Keep the final facts, rules and question matched. Include recognition, current contribution recomputation, no change, affected withdrawal, unrelated withdrawal, dependent addition and distinct support addition where valid. Preserve real earlier responses. Define the labels and score before inference. Unsupported means unsupported in the supplied ledger, not false. Test the native/basic task and the fresh-context branches first. Report all cases, eligible paired cases and all-branch performance. No final evaluation until applicable dataset checks pass. No mechanistic claims or detailed intervention experiments until reliable behavioral evidence; use fixed weights, development-selected activation analysis, aligned and mismatched controls, held-out evaluation, preservation and replication. Ask the supervisor to comment on the pilot design and results before scaling. Later prediction and repair tasks depend on the behavioral result.

**Scope discipline:** Complete the smallest defensible experiment that answers the supervisor's latest question. Avoid new datasets, tasks, models or extra conditions without a clear need. Keep exploratory work separate and retain null results. Every new checkpoint must state what is done, what is not done, why, and the next minimum action. Do not change the research question to fit the available dataset. Do not equate data construction with a completed research finding.

### Exact supervisor instructions in chronological order

### 22 October 2026

> Regarding our previous discussion on layer-wise representations, you might also find these recent papers interesting and worth exploring for further ideas:
> https://arxiv.org/abs/2606.32032
> https://icml.cc/virtual/2026/poster/63405
> https://arxiv.org/abs/2605.01844

### 23 October 2026

> For now, I suggest keeping the two directions clearly separated: continue strengthening the current NAACL paper through benchmark expansion and the multi-document scaling experiments, while developing the representation and causal analysis as a separate ACL project. The recognition-to-integration experiment is a useful bridge between the two, but the representation work remain the main focus of the ACL direction.

### 25 October 2026

> For ACL, I would suggest to pursue a more fundamental question beyond clinical evidence: how is information from a supplied document represented across layers, and when does it actually influence the answer? Particularly interesting are cases where relevant evidence is encoded but not used, or where the answer changes without faithfully reflecting the evidence.
> Start with a small frozen open-model pilot comparing no document, the original document (new documents pass to model to read and learn), and matched versions with key evidence removed or changed. Track evidence content at relevant positions across layers, then use controlled activation interventions to test its contribution to the answer. We should distinguish meaningful evidence use from generic disruption, copying or formatting effects.
> Please carefully read the FlowTracer paper and its OpenReview discussion, including the reviews and author responses. The concerns about attention as explanation, structural versus semantic tokens, and causal validation are especially relevant. Broaden the literature search around these questions and send a short experiment plan identifying what our study would establish beyond existing work.

### 7 November 2026

> For the separate ACL project, one point as discussed, is how new context changes the model’s internal representation of evidence it has already read. A useful starting point is when a new rule or constraint changes what follows from earlier facts while the facts themselves stay fixed. Does the model represent the revised relationship before it sees the next question?
> In the Qwen pilot, you could test whether intervening on that representation changes the judgements that depend on the revised relationship while leaving unrelated judgements stable. This would help us understand what the model updates internally and how it uses that update in later reasoning.
> Also you can check these papers and have a good weekend: 
> https://www.nature.com/articles/s41593-026-02395-w
> https://pubmed.ncbi.nlm.nih.gov/42839015/
> https://arxiv.org/abs/2610.15095
> https://rikiyat.github.io/blog/weight-space-programming/

### 9 November 2026

> For the ACL pilot, I suggest three experiments.
> Joint rule changes. Build paired cases with the same answers before and after any single rule change, but different answers when two rules change together. Compare the full change history with a version containing only the current rules.
> Internal representations. Keep Qwen’s weights fixed and compare activation swaps before and after a rule change. Test whether the swaps selectively affect judgements that depend on the changed rules.
> Verification and repair. Test whether Qwen can identify which conclusions need rechecking. Then compare correcting the answer alone with updating its supporting state, and see which handles the next change better.

### 16 November 2026 (research distinction)

> For ACL, we should investigate whether internal dependencies are correctly updated even when the current answer remains correct, and whether diagnosing these dependencies helps predict and repair later failures.

### 16 November 2026 (pilot and four goals)

> ACL pilot
> Start with controlled rules expressed in natural language and programmatically verified answers, using Qwen3-4B before replicating the key finding on another open model.
> For example, A and B both support C. An update removes the rule linking A to C, while A remains true. C remains supported through B. Branch the subsequent context: remove B’s support, change an unrelated rule, or restore A’s support before removing B’s. These require different judgments. Losing all support means “unsupported”, not automatically “false”.
> Compare these histories with fresh-context controls containing the same currently valid facts and rules. Establish reliable basic reasoning and reproducible update-specific failures before investing in detailed mechanistic analysis.
> The subsequent experiments should address four goals:
> Mechanism: Analyse the actual states reached during failing histories. Test suppressing invalid support and enabling surviving support separately and together. Evaluate later updates and unaffected questions, not just the immediate answer.
> Prediction: Select diagnostic rules, intervention locations and strengths on development examples, then freeze them. Given a new update, predict failure and repair benefit before answer generation on held-out dependency structures.
> Boundaries: Distinguish restoration within the same example from interventions using independent examples with aligned dependency roles. Include random and mismatched-dependency controls. Investigate alignment, example-specific content and whether repairs survive subsequent updates.
> Practical value: Test whether the diagnostic helps choose targeted rereading or full recomputation without correct answers or donor states at deployment. Compare with self-checking, full-context recomputation and explicit dependency tracking, measuring accuracy, preservation and total cost.
> Please prioritise the following readings, revisiting the relevant experiments where you have already read the paper:
> More Evidence Is Not Always More Support: examine the paired evidence controls and the distinction between recognition and verdict updating.
> Copies or Sources?: examine how repeated observations are distinguished from independent corroboration and how aggregation baselines are evaluated.
> When Context Changes: examine the selection mechanism and intervention controls; identify what our dependency-update experiments would establish beyond recovering a current value.
> Grounded Continuation: use this to inform the explicit dependency-tracking baseline and distinguish structural correctness from extraction accuracy.
> RAVEL: study how interventions are evaluated for both intended effects and preservation of other attributes.
> Evidence Withdrawal and Belief Revision: use this conceptual review to clarify support withdrawal, alternative justifications and the limitations of unchanged-answer evaluation.
> When Do LLMs Admit Their Mistakes?: study the progression from internal prediction to causal intervention and behavioural improvement.
> For each, briefly record what is already established, which experiment or baseline we should reuse, and what additional claim our experiments would test.
> For the next update, please send the matched NAACL comparison and the ACL pilot against fresh-context controls. Report individual branches and the proportion of cases correct across all required branches. These results should guide the next mechanistic experiments; please also report evidence that contradicts our hypotheses.
> Please prioritise your dissertation and let me know if you would like me to review a draft. All the best with the write-up. After submission, please share the ACL Overleaf with the proposed contributions, experimental plan and current results.

### 5 December 2026

> For ACL, continue in parallel, but prioritise the NAACL API results and response summary if time is limited. Focus on how representations across layers change when a model receives new information in context, including findings from a newly supplied paper. Use this working hypothesis: a model may correctly recognise new information without updating the dependencies needed for subsequent reasoning, even when its current answer remains correct.
> First validate the behavioural effect in controlled Qwen experiments while preparing the activation analysis. Then investigate which representation changes predict later errors and use targeted interventions to test their causal role while preserving unaffected conclusions. Extend reliable findings to Llama and another model. Review the closest literature to sharpen the hypothesis and identify broader implications, but keep the initial experiments focused and the contribution distinct from clinical evidence counting.
> Please also examine a few relevant ACL and EMNLP papers from 2025 and 2026, including award papers, for how they connect claims, experiments and limitations. Start an Overleaf outline and share it with the response summary and pilot status by 12 December. We can then decide the submission priorities after the meta-review.

### 7 December 2026 (research objective and reading)

> Also please keep me updated about the ACL (particularly the experiment design), and share the overleaf with me.
>
> You can also read these papers, and see if can get any inspiration:
>
> https://transformer-circuits.pub/2026/priorities-update
>
> https://arxiv.org/abs/2610.07168
>
> https://hazyresearch.stanford.edu/blog/2026-11-25-platos-key
>
> https://arxiv.org/html/2611.41696v1
>
> https://transformer-circuits.pub/2026/priorities-update
>
> https://www.alphaxiv.org/abs/2611.31154
>
> Fisher-R1: Training LLM Agents for Reliable Hypothesis Testing. ArXiv:2608.07437v2 
>
> We need to identify a broader phenomenon and develop a mechanistic hypothesis that can be tested through targeted interventions. In particular, we want to understand how a model’s internal representations change after it reads a paper in context, and how those changes affect subsequent reasoning. Please let me know if you have any questions.

### 7 December 2026 (HPC)

> Many thanks for the update. Yes please apply for the hpc access and you can list me as your supervisor mentioning we are preparing for the ACL conference and ddl is tight. You can also copy me in.

### 9 December 2026 (historical)

> For ACL, I suggest sharpening the question: when new information changes the dependency between existing pieces of evidence, can the model selectively recompute their contributions? For example, learning that two reports share a trial should change their combined evidential weight without changing their contents or weakening unrelated evidence.
> Please compare provenance supplied upfront versus revealed later, with and without an earlier aggregation answer, and include a fresh-context condition containing the final corrected information. Then test several follow-up changes, such as withdrawing an independent source or adding another same-trial report.
> The aim is to distinguish incorrect source binding, failure to recompute an earlier aggregation, and indiscriminate confidence reduction. Any subsequent activation intervention should change the relevant pattern of follow-up judgments while preserving unrelated judgments—not merely flip one answer. “Same current answer, different future updating” already has close prior work, so dependency-specific revision needs to be our focus.
> Please share the Overleaf link, behavioural pilot design, and initial results when available, so I can comment directly before we scale up.


## 8. Latest supervisor instructions — 11 December 2026

**Status:** Controlling guidance, supplied in the user message with the paired formula image. Not completed experiments or approval to run at scale. The Overleaf link has already been shared according to the user; do not mark the requested pilot materials as shared until actually sent.

### Exact supervisor email (formula image transcribed in place)

> Dear Mukand,
>
> Thank you for the careful work. The structured dataset, programmatic verification and separation of development and evaluation cases provide a useful foundation. Your observation that late provenance and earlier answers have not yet produced a clear disadvantage is also important: we should let these results guide the paper’s claims.
>
> I suggest the following priorities for the two projects, particularly ACL.
>
> **1. NAACL: consolidate the recognition–aggregation finding.**
>
> Keep the main claim focused on models correctly identifying shared study origins but still treating the reports as independent support. Present recognition and aggregation results matched by family and repetition, alongside the grouping intervention and independent-support controls.
>
> Please clearly document the direct API comparisons, configurations and exclusions, including the missing valid independent-support responses for CF-P2. If feasible within the current revision, compare raw reports, the same reports with an explicit source mapping, and reports grouped by source. Keep the evidence content unchanged and do not supply the correct count. This would help distinguish difficulty extracting provenance from difficulty using it.
>
> **2. ACL: sharpen the central question.**
>
> The stronger question is:
>
> *When a model updates or reuses a conclusion, does it preserve the dependencies that determine when that conclusion remains supported?*
>
> The current pilot establishes an aggregation failure, but not yet a specific failure caused by delayed information or commitment to an earlier answer. We should therefore avoid making those effects the central claim unless the new experiments establish them.
>
> One mechanism worth testing is that a derived conclusion becomes treated as an independent fact when reused, so withdrawing its original support no longer changes downstream reasoning. This is a hypothesis to distinguish from simpler explanations, including counting reports, misunderstanding the rules or failing at static inference.
>
> **3. Validate the logical task before running all 5,427 responses.**
>
> Please check that the reference answers follow from the task semantics, rather than only from the selected proof graph:
>
> - An annotated EntailmentBank proof need not be the only valid proof. Use explicit, complete rules for the controlled task and audit the natural-language mapping separately.
> - If A is initially supplied as an independent fact, subsequently describing its derivation does not automatically remove that independent support. Any change in its status must be explicit.
> - Withdrawing a premise means a conclusion may become **unsupported under the supplied rules**, not necessarily false.
> - Include alternative support paths: removing one premise should not invalidate a conclusion that still has another complete derivation.
>
> **4. Run a small diagnostic pilot before expanding.**
>
> Retain the upfront/late-information and earlier-answer controls, but first establish reliable performance on fresh-context static versions.
>
> Then test whether reusing an intermediate conclusion introduces additional errors. Compare the original premises and rules with the same information plus an explicitly derived intermediate conclusion, while keeping all original dependencies available. The added conclusion must not count as new independent evidence. A separate comparison between a verified structured memory and a generated summary can test whether failures arise during memory construction or subsequent use.
>
> Include paired structures that have identical current answers but require different future revisions. For example:
>
> P = (a ∧ b) ∨ (c ∧ d)
>
> P = (a ∧ c) ∨ (b ∧ d)
>
> With all premises available, both support P; every single-premise withdrawal also preserves P. Withdrawing a and b distinguishes them. Such cases test whether models use the joint dependency structure rather than simple counts or isolated premise importance.
>
> Measure affected-conclusion revision, preservation of unaffected conclusions, alternative-path preservation and restoration separately. Please also audit raw outputs and evaluation code behind the identical predictions in all 384 comparisons.
>
> **5. Make mechanism analysis conditional on the behavioural results.**
>
> If a reproducible failure remains despite correct static inference and dependency recognition, distinguish whether the relevant structure is inadequately represented, represented but not used, or used incorrectly during multi-step propagation.
>
> Probes alone will not establish this. An informative activation intervention should change the appropriate pattern of responses across several future withdrawals and restorations, while preserving unrelated conclusions. Use matched donors, control interventions and held-out dependency structures; a single answer flip is insufficient.
>
> Please first share the Overleaf draft, a small set of fully worked examples, the reference-answer code and the proposed pilot matrix. Report independent cases and structural families separately from response counts. I would keep controlled logical reasoning as the ACL core, with a small clinical transfer experiment only after the mechanism is clearer.
>
> Thanks.

### 8.1 NAACL task tracker (proposed execution order)

- [ ] **N1 — Consolidate existing evidence (0 new calls).** Join recognition and aggregation by family, repetition, model, effort, input version and matched condition. Report valid matched denominators, exclusions, quotation validity, flags versus explanations, grouping and independent-support preservation. Repetition matching is not a claim about shared hidden model state. Keep submitted, Codex, API and extension cohorts separate. Report nulls and counterexamples.
- [ ] **N2 — Resolve CF-P2 accounting (0 calls initially).** Identify the precise run with missing valid independent-support responses; distinguish absent, invalid, and valid-but-wrong. The available 300-call direct API archive contains CF-P2 distinct-update responses: medium 4/5 valid, 2/4 preserve; high 5/5 valid, 4/5 preserve. These do not resolve a missing historical cohort. Record the precise missing cohort, and only if essential run a separately labeled matched repair cohort (e.g. five repetitions per missing condition, with fixed controls). Keep all original attempts; no retry-until-valid or replacing old results.
- [ ] **N3 — Three-arm source presentation test (conditional).** First check existing E1/E2/E3 and grouped runs to avoid duplication. Compare (R) raw reports, (M) same reports plus verified report-to-source mapping, (G) same reports grouped by source with the same mapping. Preserve report passages, question, task instruction, report IDs and model settings; control ordering and measure token differences. Do not state the correct count or change counting instructions across arms. Evaluate both same-study over-credit and valid independent support; verify quotations and explanations. Proposed fixed minimum: CF-P1, CF-P2, CF-P3, P5R, P6R × two update types × three arms × five repetitions = 150 planned calls for one pinned effort/model. A budget-limited prespecified three-family scope gives 90 calls, not a replacement for the five-family claim. Only reuse existing raw-arm slots if exact input/instruction/configuration match. Prespecify all arms and stop rules before seeing outputs. Smoke slots are part of the budget. No A/D/H expansion needed for the narrow claim. ADVANCE and EVOLVE can be a separate prespecified extension if needed; INSITE/iMIA is descriptive, not a direct independent-support control.
- [ ] **N4 — Revise manuscript and response.** Show matched tables and denominators, document model and interface differences, and distinguish observed independent-credit flags from changes in final verdict or clinical evidence strength. Do not claim universal failure or that higher effort necessarily removes it.

Existing evidence checked 11 December: `direct_api_gpt56_luna_medium_high_300.zip` README and summary (300 planned across five families; 145/150 valid medium and 144/150 valid high); `clinical_evidence_corpus for ARR(1).zip` archived ARR tracker and ARR21 GPT-5.6 extension README (seven new families, 210 planned, 207 valid; three provenance, three applicability, one direction). Historical and direct API cohorts must not be pooled. These are source-summary checks, not a new full raw-response rescore. No new calls made.

### 8.2 ACL task tracker (controlling order)

- [x] **A1 — Audit old 384 comparisons, zero inference.** Locate exact run, raw messages, predictions, code and configurations. Reparse independently, verify pairing and prompt hashes, check actual history versus fresh prompt, check cache/key reuse, labels, extraction, truncation, and whether apparent equality is real. Report all pairs and denominators, not an assumed bug. Checkpoint 11 December 2026: the relevant run was identified from prior correspondence as `acl_provenance_v7` (reported 96 cases, 4,032 calls and 384 matched addition comparisons). Its raw archives and evaluation code are not present in the current mounted files or discoverable by the exact-name Library searches. Historical run identity is recovered, but the raw-output audit remains blocked pending the artifacts. Do not treat prior summary counts as independently reverified.
- [ ] **A2 — Task semantics and oracle.** Preserve V1.1 immutable. It has 81 source-derived cases, 681 premise occurrences, 22 exact-overlap components (6 development, 16 reserved), 5,427 planned rows, and no inference in that release. Computational verification of one selected graph does not prove complete natural-language entailment. Build a separately versioned diagnostic task with explicit finite facts and complete rules, no outside inference, an explicit direct-to-derived-only status correction, and correct alternative derivations. V1.1 already has an explicit status correction and closed supplied-rule instructions; audit their wording and actual rendered prompts, not assume they are absent. Separate semantic human review from deterministic graph checks. Implement least-fixed-point forward chaining over all active rules and a second independent verifier (e.g. exhaustive truth/support enumeration on small acyclic graphs). A conclusion is supported if at least one complete active proof exists. Withdraw rules/premises explicitly and restore original availability. Preserve unaffected Q. Distinguish direct assertions from derived-only summaries. Do not use missing optional external text mappings as a blocker for a purely supplied-rule task; required model-visible information must remain valid.
- [ ] **A3 — Alternative paths and paired joint withdrawals.** Search the original source for verified multiple derivations; do not invent an original annotation or claim independence. If the source lacks the exact topology, use the supervisor's explicitly controlled logical patterns as a separate labeled diagnostic cohort, with audited natural-language rules; never pass these off as published original proofs. Include at least the two matched structures shown in the email, all-present, each single withdrawal, all six two-premise withdrawals and restoration; include unrelated control Q. Same four facts and same number of rules, with only rule grouping changed. Under X=(a AND b) OR (c AND d), removing a,b leaves P supported via c,d; under Y=(a AND c) OR (b AND d), removing a,b leaves P unsupported. Restore a while b remains absent: both supported (X via c,d; Y via a,c). These statements describe formal rule support, not truth or independent clinical corroboration. Enumerate all 16 premise-availability subsets for each graph in the oracle. Count parent pairs and structural families separately; two formulas alone are not two independent generalization populations.
- [ ] **A4 — Share pilot materials and confirm scope.** Overleaf already shared per user; send/update worked examples (one original and one explicitly constructed pair), reference-answer code, pilot matrix, planned denominators, and limits before scaling. Licensing and independent semantic review remain applicable gates. Do not mark as sent automatically.
- [ ] **A5 — Small fresh static Qwen3-4B pilot first.** Freeze model revision, decoding, prompts, scoring, competence gate and development selection; CPU audit, tokenizer and smoke before inference. Use development representatives only. Proposed starting size: six source-derived representatives plus a separately counted small controlled paired cohort; include alternative-path, joint and unaffected controls. Compare matched static snapshots; no delayed-history claim if static inference is unreliable. Record actual generated outputs and all invalid attempts. Use an agreed prespecified competence threshold and report all cases plus conditional eligible cases. Freeze the final call matrix only after A2–A4; no 5,427-row run yet.
- [ ] **A6 — Reuse and memory diagnostic.** With original premises and rules unchanged, compare no intermediate summary against the same context plus an explicitly derived intermediate statement (not a new premise). Test withdrawals and restoration after reuse, and verify dependency recognition separately. Then compare a verified structured memory versus model-generated memory under matched available information, with a full-context control. Audit generated memory for missing, false or wrongly independent dependencies; separate construction from use. If needed include a verified prose summary with matched content to help distinguish structure from correctness. Retain upfront/late × prior-answer/no-prior-answer controls and fresh final context, actual earlier answers and matched final states. Score affected revision, unaffected preservation, alternative-path preservation and restoration separately and all branches jointly. Do not infer delayed-information or prior-answer disadvantage unless observed.
- [ ] **A7 — Mechanism, conditional on behavior.** Only proceed if reproducible selective failure remains despite reliable static inference and dependency recognition. Compare inadequate representation, represented-but-unused, and propagation errors; probes alone insufficient. Develop interventions on development cases with fixed weights, matched donors, no-intervention/random/mismatched controls, multi-branch withdrawal/restoration and unrelated preservation. Freeze and test held-out structures; replicate reliable findings on other models. If no eligible failure, report null and reassess rather than search for a desired effect.
- [ ] **A8 — Later clinical transfer.** Small real clinical study only after controlled mechanism is clear. No new clinical family discovery now. Keep clinical source provenance, independent corroboration and formal logical support separate. Belief-R and BeliefBank remain optional separate baseline/related-work resources; no automatic expansion.

**Tracking rules:** Use these IDs in future notes and reports. Each task remains pending until its evidence is saved. Record status, exact artifacts, independent cases, structural families, response counts, failures, and next action. No model calls or data changes are authorized merely by adding this plan. The older V1.1 dataset is a verified construction release, not a validated complete new experimental protocol. Do not delete raw data, old result records or code. Maintain one current master instruction file; historical quotations within it are retained for traceability.


### 8.3 A1 audit checkpoint — 11 December 2026

**Status: In progress, blocked by missing V7 raw artifacts. Zero new model calls.**

- Inspected the available archive inventories, including `acl_runs.zip`, `acl_revision_v3_runs.zip`, `acl_V4_pilot.zip`, `qwen_pilot_calibration_results.zip`, `results_2048.zip`, and `published_v2.zip`. These are other runs, not the exact V7 run. Also checked the mounted ZIP member names for the V7 archives and searched the conversation and Library by filename.
- Prior discussion identifies `~/acl_provenance_v7`, `experiment.py`, `submit.sh`, `run.slurm`, frozen `data/`, and `runs/dev_results.zip` plus `runs/evaluation_results.zip`. Reported split counts: 1,344 development and 2,688 evaluation responses; these counts have not been independently checked in this checkpoint.
- Obtain one archive containing the original V7 code, frozen data, configurations, raw prompt/message records, raw responses, and existing summaries for both runs. Preserve originals. If raw messages or outputs are absent in the result ZIPs, obtain the corresponding run directories too.
- Once accessible, reparse raw predictions independently of saved labels, verify row IDs and all 384 pair keys, inspect the actual prompt/history differences and token/prompt hashes, check cache/resume collisions and truncation, recalculate gold and correctness, and report genuine equality versus pipeline artifacts. Inspect correctness separately from prediction equality. Do not initiate a GPU rerun to fill an evidence gap.
- A1 stays unchecked until this audit is complete. A2 and later tasks remain pending. No frozen dataset or historical result was changed in this checkpoint.

### 8.4 A1 completion checkpoint — 11 December 2026

**Status: Raw-output audit complete; reproduction caveats remain. No new model calls.** Supersedes the missing-archive status in 8.3.

- User supplied `ACL_A1_V7_AUDIT.zip`; independent audit artifacts are in `ACL_A1_V7_AUDIT_REPORT.zip`. All 4,032 saved records, 96 fictional cases (32 development, 64 evaluation), planned and actual histories, hashes, independent prompt-derived gold labels and parsed scores checked. 1,984/4,032 correct; 4,032 valid; zero scoring mismatches, duplicate input token sequences, recorded failed attempts or capped outputs.
- All 384 history addition pairs have distinct inputs, correct answers differing by one count, and identical parsed answers, raw output text and output token sequences. Fresh controls: 95/96 identical. No pair has both answers correct. Existing-report binding 480/480; fresh current counting 33/96. Binding is not an addition-specific source-recognition test. No eligible late-answer follow-up slots under the original eligibility definition; no conditional failure rate is estimable.
- This supports an aggregation error in the saved controlled run, not a proven history-specific or prior-answer effect or internal mechanism. V7 fictional cases share a controlled topology; domain split does not establish structural generalization.
- Original generator build.py, test_experiment.py, METHOD.md, README.md and offline test log absent; pinned model/tokenizer not available locally. Full generator rerun, re-tokenization, token decoding and GPU reproduction not performed. No observed pairing, extraction, or saved-input reuse defect; no claim of proving runtime authenticity.
- A2 is next: explicit complete logical semantics, multi-proof oracle and independent verifier. A3 paired structures and alternative support paths follow. No large V1.1 run, no mechanistic experiment yet.


### 8.5 A2 formal validation checkpoint — 11 December 2026

**Status: A2 formal CPU work complete; independent human semantic review pending. A3 is next for data/design construction; no model calls authorized.**

- Preserved `ACL_LOGICAL_REASONING_DATA_V1_1_CORRECTED.zip` and original EntailmentBank archive unchanged. Created `ACL_A2_SEMANTICS_VALIDATION.zip` containing a separately versioned explicit rule ledger, multi-path oracle, independent verifier, prompt renderer, format parser, audit records and preliminary language-review notes.
- Semantics: named atomic propositions; complete supplied enabled rules; AND within a rule, OR between sufficient rules; direct availability separate from derivations. Explicitly withdraw direct A when correcting its provisional status; simply enabling a rule does not revoke direct A. Derived-only reminders do not add direct assertions. Return nested inclusion-minimal direct support sets; unsupported is not false. Do not conflate support sets with proof counts or evidence weight.
- Verified 81 source records, 681 premise occurrences, 581 original rules, 162 required source cards, 5,427 legacy reference rows, 648 distinct case states, 81 direct-status transitions. Zero label mismatch and zero disagreement between two formal algorithms. All four audit outputs byte-identical on repeat execution. Legacy one-path labels agree under the old output format; no new pilot rows generated.
- 13 software tests passed, including both supervisor formulas over 16 availability states each and 64 small generated rule graphs over eight availability states each. These are unit tests, not research cases. A third independent Boolean truth-model verifier checked the small-graph cases.
- Separate preliminary assistant review of six original development representatives found language scope/quantifier assumptions in several source proofs. Exact source mapping is not independent human semantic approval. Keep formal closed-rule interpretation explicit; no invented source annotations, no claim that annotated proof is the only natural-language proof. Licensing, independent review, tokenizer and GPU gates remain pending.
- A3 must construct and verify alternative-path/paired-withdrawal research cases separately. If no native paired structure is verified, use explicitly labeled supervisor-controlled diagnostic examples, not purported native proofs. A4 pilot materials and A5 static pilot follow. A7 remains conditional on reproducible behavior.

### 8.6 A3 diagnostic construction checkpoint — 11 December 2026

**Status: A3 bounded source screening and formal diagnostic construction complete; independent review and final pilot approval pending. A4 next. Zero model calls.**

- `ACL_A3_ALTERNATIVE_PATHS.zip` preserves the A2 oracle and includes complete screening ledgers, source references, five native ProofWriter candidate theories, the supervisor X/Y pair, offline reference states, verification and reconstruction code. Original V1.1 81 cases unchanged.
- EntailmentBank Task 1: 1,840 records screened, zero repeated rule head IDs. Ten repeated intermediate-text records have identical normalized immediate inputs; no native distinct annotated alternative from this check. Do not infer absence of other valid proofs.
- ProofWriter V2020.12.3: 23,128 OWA NatLang/depth-2/3/5 original records screened, 8,991 positive unary unique theories, 1,287 with native-proof-verified disjoint support sets, seven exact two-by-two queries, five theories with disjoint native Q. No exact matched native X/Y pair within the screened scope. All five candidates original train; published synthetic benchmark, separate exploratory development cohort only. No fresh natural science proof invented. Exact IDs absent in scanned text members of eight historical archives; nested members and semantic overlap not exhausted.
- Implemented the supervisor's two P formulas exactly, adding only an explicitly constructed unrelated Q=e AND f. One parent pair and one structural family, not two independent generalization samples. Initial and all single-withdrawal verdicts match; four of six joint withdrawals distinguish X/Y. Both support-set references and binary verdicts stored; current support sets are not identical across X/Y. Checked all 16 masks per structure, controls and restoration.
- 105 native reference rows + 46 constructed reference rows = 151 offline rows (130 distinct case states); no oracle disagreements. Both formal algorithms checked all rows, third Boolean truth-model oracle checked constructed rows. 13 A2 software tests pass; 14 data files byte-identical on repeat. No final inference matrix or approval; independent semantic review, license, structural sampling and tokenizer/model gates remain pending.
- A4: share worked original science and separately labeled controlled examples, code, pilot matrix and competence criteria before scaling. Consider five native candidates only as separately reported exploratory diagnostics, not required replacements. No A5 GPU call until applicable gates; no mechanism claim yet.

### 8.7 A4 supervisor materials checkpoint — 11 December 2026

**Status: A4 proposal and CPU verification complete; sharing and approval pending. A5 preflight next. Zero model calls.**

- `ACL_A4_SUPERVISOR_PILOT_PACKAGE.zip` contains the three-page review brief, standalone Overleaf LaTeX, tested multi-path oracle, source-linked development ledgers, proposed static matrix, prompt renderer, scorer, test and verification logs and checksums. Live Overleaf not edited or sent.
- A5 core proposal: six existing EntailmentBank development representatives, seven distinct static snapshots each (42 rows/calls); supervisor X/Y pair, twenty distinct snapshots per variant (40 rows, 39 unique calls because one pair of messages is identical). 82 state rows and 81 unique generations in total. Optional five original synthetic ProofWriter theories add 90 distinct states/calls. Entire proposal 172 rows, 171 unique messages. Separate cohorts, six EB overlap groups, one constructed parent pair, five PW source theories. Six, one and five exact role-colored topology classes respectively; not independence guarantees. All are development only; no reserved changes.
- All 172 reference labels agree between the two algorithms, all 13 software tests pass, all 172 gold/parser and malformed-output checks pass, three renderer spot checks pass. Three plan files reproduced byte-identically. Original source archives separate. No new model performance numbers.
- Proposed competence gate for discussion: >=90% exact state-row accuracy in each core cohort, >=5/6 EB cases correct on all seven states, all 32 X/Y availability-mask P/Q verdict pairs correct. Direct-status and unrelated-control checks required for conditional analyses. These thresholds are not established standards or supervisor-approved. Report valid/attempted, exact support sets, binary verdict, affected revision, unaffected preservation, alternative path preservation and all-state correctness. Static snapshots are not history restoration.
- Share brief, code and matrix with professor alongside existing Overleaf link. A5 needs remaining independent language/permission checks, supervisor feedback, model/tokenizer pinning, runner validation, tokenizer preflight and smoke. Later A6 uses matched fresh/history and derived-only reminders, separate binary-verdict pair and recognition controls, actual prior answers and verified ledger vs generated summary. Freeze those rows only after static validation. A7 remains conditional; no final evaluation authorized.

### 8.8 A5 execution-preparation checkpoint — 11 December 2026

**Status: Runner and CPU checks complete; real tokenizer preflight, GPU smoke and static pilot pending. Zero new model calls.**

- `ACL_A5_FRESH_CONTEXT_RUNNER.zip` contains the unchanged A4 materials and a separate GPU runner, Hydra scripts, CPU validation, 12 runner tests and instructions. The frozen A4 core matrix is unchanged: six EB development groups (42 rows), supervisor X/Y one controlled parent pair (40 rows, 39 unique prompts), 82 state rows/81 unique calls. Optional ProofWriter and reserved rows not executable by this runner. Gold never passed in model messages.
- Pinned the previously recorded V7 model `Qwen/Qwen3-4B-Instruct-2507` revision `cdbee75f17c01a7cc42f958dc650907174af0554`, torch 2.8.0+cu128, transformers 4.57.3, networkx 3.6.1. Greedy BF16 eager generation, seed 0, cap 512 (new proposed cap for nested support answers), total context budget 4096. Other dependency versions and tokenizer/config hashes pinned by Hydra preflight and checked on resume. Actual local model snapshot and tokenizer not available in the preparation environment; full weight hashes not computed. Hydra resource settings reused from archived V7 scripts, not live verified.
- Offline checks: 82 labels and messages reproduced from the original EB archive and controlled ledger; two oracles agree; all 82 gold, invalid and cap handling checks against A4 scorer; 12 runner tests and 13 existing oracle tests pass. Mock 8-to-73 resume, 81-call accounting, retry/failure/interruption, tamper, empty result and gate tests passed. Mock records excluded; no real tokenizer or inference run. ZIP clean extraction/checksums/validation passed.
- Before inference, obtain supervisor feedback on A4 and resolve applicable independent semantic review, permission and native baseline gates or document agreed scope. On Hydra run `python runner.py validate` and `python runner.py preflight` after extracting A5 beside the original EB ZIP. The preflight performs real tokenizer checks without generation. If approved, `bash submit.sh smoke --approve` (8 unique calls, part of 81), inspect actual raw outputs and summary. Only if technical smoke passes and competence reviewed, explicitly submit `bash submit.sh core --approve` (73 remaining). No retry of valid/invalid completed outputs, only explicitly logged failed/interrupted attempts. Keep all raw records and attempts; no optional/reserved or A6 automatic launch.
- A4 proposed competence criteria unchanged: EB >=38/42 exact, X/Y >=36/40 exact, >=5/6 EB all seven correct, 32/32 X/Y mask rows all binary verdicts correct. Examine direct-status and unaffected controls per case as well. Report static endpoint metrics separately; not history restoration or mechanism evidence. Upload `ACL_A5_RESULTS.zip` after smoke or core for independent analysis before A6. No claim of static competence until actual model responses exist.
