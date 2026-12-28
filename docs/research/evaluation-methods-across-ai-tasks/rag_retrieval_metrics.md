# Retrieval and RAG Evaluation Methods

## What retrieval-ranking metrics measure and require

### Takeaway
Use label-based ranking metrics when a query set has relevance judgments for candidate documents/passages. Recall@k emphasizes finding relevant evidence, Precision@k the usefulness of the returned top-k set, MRR the rank of the first relevant result, MAP the positions of all relevant results across queries, and nDCG graded relevance with rank discount. Their scores are conditional on the judgment pool, relevance policy, cutoff, and aggregation protocol.

### Cited Findings
- For a query with a binary relevant set R and top-k output S_k: Recall@k = |R ∩ S_k|/|R|; Precision@k = |R ∩ S_k|/k. Both require a relevance set per query; recall is only as complete as those judgments. [TREC 2021 overview](https://trec.nist.gov/pubs/trec30/papers/Overview-2021.pdf)
- Reciprocal rank is 1/rank of the first relevant result (0 if none); MRR averages reciprocal rank across queries. It needs relevance labels but is indifferent to later relevant items once the first is found. [Introduction to Information Retrieval, ch. 8](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-of-ranked-retrieval-results-1.html)
- Average precision averages precision at ranks where relevant items occur, normalized by the number of relevant items; MAP is its mean across queries. It rewards retrieving multiple relevant items early and needs binary relevance judgments. [Stanford IR book, ch. 8](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-of-ranked-retrieval-results-1.html)
- DCG discounts gain by rank; nDCG normalizes against the ideal ordering and supports graded labels (e.g., multiple relevance grades). It is rank-sensitive and needs a documented gain mapping for grades. [Stanford IR book, ch. 8](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-of-ranked-retrieval-results-1.html); [TREC 2021 overview](https://trec.nist.gov/pubs/trec30/papers/Overview-2021.pdf)
- TREC uses pooled judgments: only top-ranked items from selected submitted runs are assessed, while traditional MAP treats unjudged items as nonrelevant. This can undercount novel relevant items; shallow pools may bias against systems returning underrepresented document types. [TREC 2021 overview](https://trec.nist.gov/pubs/trec30/papers/Overview-2021.pdf)
- BEIR evaluates retrieval across 18 heterogeneous public datasets/tasks and reports that BM25 is a robust baseline while reranking/late interaction average strong zero-shot performance at higher compute cost; one benchmark score is not universal evidence of domain performance. [BEIR paper](https://arxiv.org/abs/2104.08663)

### Inferences
- Retrieval metric records should preserve k, relevance threshold/grade mapping, qrels version, judged-versus-unjudged policy, query weighting, and per-query scores. Otherwise comparisons can silently change meaning.
- Retrieval metrics diagnose the retriever only insofar as the judged documents represent the evidence needed by the application. Passage-level labels and document-level labels are not interchangeable.
- MRR is appropriate when first-hit success dominates; it can conceal poor coverage after rank one. MAP/nDCG better reflect multiple useful hits, while recall@k is useful when downstream synthesis needs broad evidence. No single metric expresses all these costs.

### Gaps
- Metrics alone do not define what counts as “relevant” for a particular user task. That requires task-specific annotation guidance and ideally assessor agreement reporting.

## Answer grounding, relevance, correctness, and context quality

### Takeaway
Faithfulness/groundedness measures support from supplied context, while answer correctness measures agreement with a reference or adjudicated facts; answer relevance asks whether the response addresses the request. Context precision and context recall measure different retrieval properties, often with LLM-derived claim or sentence judgments. These are not interchangeable, and many common implementations are judge-dependent.

### Cited Findings
- RAGAS faithfulness decomposes the generated answer into claims/statements, asks an LLM whether each is inferable from retrieved context, and divides supported statements by total statements. This tests evidence consistency, not truth independent of that context. [RAGAS paper](https://aclanthology.org/2024.eacl-demo.16.pdf)
- RAGAS answer relevance assesses whether the answer directly addresses the question; its paper’s method generates candidate questions from the answer and compares their embeddings with the original query. The authors explicitly separate relevance from factuality. [RAGAS paper](https://aclanthology.org/2024.eacl-demo.16.pdf)
- RAGAS’s original context relevance extracts context sentences deemed crucial to answering the question, with a focus on penalizing redundant context. Current Ragas docs distinguish Context Precision, Context Recall, Response Relevancy, and Faithfulness and note that LLM metrics may require one or more LLM calls. [RAGAS paper](https://aclanthology.org/2024.eacl-demo.16.pdf); [Ragas metrics docs](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/)
- Reference-based answer correctness can use exact/string matching, task-specific normalization, semantic comparison, or rubric-based human/LLM judgment. Ragas lists factual correctness, semantic similarity, exact match and string similarity as distinct metric families, reflecting different assumptions. [Ragas metrics docs](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/)
- ARES evaluates context relevance, answer faithfulness, and answer relevance with trained lightweight judges; it uses a small human-labeled sample with prediction-powered inference to mitigate judge errors and provide uncertainty estimates. [ARES paper](https://aclanthology.org/2024.naacl-long.20/)

### Inferences
- Keep at least two axes separate: answer support by retrieved evidence and answer correctness against task truth/reference. A faithful answer can faithfully repeat incomplete or erroneous context; a correct answer may use prior model knowledge and still fail a strict context-grounding criterion.
- Context recall based on whether reference-answer claims are supported by retrieved chunks differs from conventional Recall@k over relevant document IDs. Name the operationalization explicitly.
- When using judges, store judge model/version, prompt/rubric, input fields, raw rationale/verdicts, and score aggregation so results can be recalculated and audited. Compare a human-labeled reference subset and report agreement/uncertainty, not just the aggregate judge score.

### Gaps
- “Answer correctness” has no universal metric for free-form answers. The right reference representation depends on task (atomic facts, accepted variants, execution result, or expert rubric).
- A judge score’s calibration does not transfer automatically across domains, prompts, answer styles, or judge model versions; local validation is needed.

## Citation correctness and abstention

### Takeaway
Citation evaluation must test whether citations actually support claims, whether claims that need evidence are cited, and whether citations identify the right source/span. Citation presence alone is insufficient. Abstention requires a labeled answerable/unanswerable set and joint reporting of missed abstentions and unnecessary refusals alongside answer quality or coverage.

### Cited Findings
- ALCE is an end-to-end benchmark for answers with citations and separates fluency, answer correctness, and citation quality; it uses NLI-based support judgments and dataset-specific correctness checks, then compares automatic metrics with human judgments. [ALCE paper](https://aclanthology.org/2023.emnlp-main.398/)
- ALCE’s analysis found that 49% of ChatGPT baseline generations on ELI5 were not fully supported by cited passages; closed-book answers with post-hoc citations could remain correct while having worse citation quality. This demonstrates that answer correctness and citation support are distinct. [ALCE paper](https://aclanthology.org/2023.emnlp-main.398/)
- For citations, precision can penalize irrelevant citations and recall can penalize missing citations; claim-level annotation is needed to identify whether a cited passage entails/supports a claim and whether each supportable claim has a citation. [ALCE paper](https://aclanthology.org/2023.emnlp-main.398/)
- Abstention evaluation needs both answerable and unanswerable examples. A documented implementation reports decline precision (declines on truly unanswerable cases), decline recall (unanswerable cases declined), F1, answerable-question coverage, selective accuracy on answered items, and overall accuracy including correct declines. [Unified KG RAG evaluation guide](https://github.com/awslabs/unified-kg-rag-on-aws/blob/main/docs/guides/evaluate.md)
- AbstentionBench emphasizes that unanswerability includes more than absent facts: unknown answers, underspecified questions, false premises, subjective interpretations, and outdated information. [AbstentionBench](https://arxiv.org/abs/2506.09038)

### Inferences
- Citation precision/recall should be calculated over claim-citation relations, not raw URL counts. Useful subchecks include citation resolves, source is in the permitted corpus, source supports the attached claim, and all material factual claims have support.
- Report risk versus coverage (or answerable accuracy versus answer coverage) across abstention thresholds. Optimizing refusal rate alone rewards blanket refusal; optimizing answer accuracy only on answered cases can hide low coverage.
- A RAG task-success score should define success end-to-end: correct answer or appropriate abstention, supported by admissible evidence, with acceptable citation behavior where required. Preserve component metrics for diagnosis.

### Gaps
- Citation support may require expert review in technical/high-stakes domains; NLI or LLM entailment models are proxies and can fail on tables, qualifiers, temporal scope, and multi-hop support.
- There is no universal cost ratio for a false answer versus a needless abstention. The application must define the harm and acceptance threshold.

## Judge calibration, single-metric optimization, and failure modes

### Takeaway
Treat model-judge metrics as measurements requiring validation, not ground truth. Calibrate against task-specific human references and inspect disagreement and bias. A composite or single headline score can reward shortcuts, so retain independent retrieval, correctness, grounding, citation, abstention, and operational checks.

### Cited Findings
- ARES uses human-labeled datapoints with prediction-powered inference to correct for judge prediction errors and quantify confidence, demonstrating a practical hybrid of automated scoring plus human reference labels. [ARES paper](https://aclanthology.org/2024.naacl-long.20/)
- A study of 12 LLM judges across MT-Bench and DevBench found systematic position bias in pairwise evaluation, with stability and position-consistency measures proposed to audit it. [Judging the Judges](https://arxiv.org/abs/2406.07791)
- The ALCE paper evaluates fluency, correctness, and citation quality separately and reports systems that improve one dimension without improving another (e.g., closed-book post-hoc citation can preserve correctness but degrade citation quality); it motivates multi-axis evaluation against metric gaming. [ALCE paper](https://aclanthology.org/2023.emnlp-main.398/)
- BEIR shows heterogeneous datasets change system ordering/performance and underscores the limits of conclusions from one retrieval dataset. [BEIR paper](https://arxiv.org/abs/2104.08663)
- TREC pooling assumes unjudged documents are not relevant; shallow pools can favor the document types represented in pools. [TREC 2021 overview](https://trec.nist.gov/pubs/trec30/papers/Overview-2021.pdf)

### Inferences
- Calibration workflow: define rubric and target population; create a stratified human-reviewed reference sample including edge/failure cases; blind reviewers to system identity where practical; compare judge outputs with human labels (agreement plus confusion/calibration or uncertainty); adjudicate disagreements; recheck after prompt/model/domain changes.
- A judge can be consistent yet systematically biased. Use repeated runs, swapped candidate order for pairwise judges, and human adjudication to reveal variability and position effects.
- Metric optimization can produce: high faithfulness on trivially short/empty answers; high context precision by retrieving too little and losing needed evidence; high answer relevance with incorrect content; high citation coverage with unsupported citations; or high selective accuracy by refusing most questions. Track paired metrics and representative examples.
- End-to-end quality needs a task-success measure with explicit user costs, plus component measures that locate retrieval, synthesis, citation, and abstention failures. Avoid collapsing metrics with incompatible denominators into an unqualified average.

### Gaps
- Judge performance and optimal sample sizes depend on domain, rubric, prevalence, and error costs; no universal human-sample size or agreement threshold is supported across tasks.
- LLM-judge positions and tendencies change with judge model/version and prompt design. Published bias studies establish risks, but do not certify any particular local judge.
