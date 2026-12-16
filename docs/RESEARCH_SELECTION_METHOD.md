# How the Scientific Research Selection Pipeline Works

Last updated: 2026-12-16

## Executive summary

The engine is a staged literature-triage system. It does not ask an AI model to read every paper. It first retrieves a bounded set of recent records, removes duplicates, extracts problem and method statements using deterministic rules, maps exact phrases to a versioned technical ontology, and only then forms cross-disciplinary paper pairs. A small number of the strongest, task-aligned pairs may receive a free-tier adversarial AI review.

**Important coverage boundary:** the current production workflow is not yet searching hundreds of thousands of papers per run. Its default is a seven-day publication window and up to 100 results from each of OpenAlex, arXiv and Europe PMC, plus at most 20 older OpenAlex citation-expansion records. That produced 315 unique records in the latest successful scan. The large-scale design is described at the end of this document; it must not be confused with what is currently deployed.

The engine produces research leads and testable hypotheses, not validated discoveries.

## 1. Retrieve records from public research indexes

Three sources are queried independently:

| Source | What it contributes | Current query and cap |
|---|---|---|
| OpenAlex Works API | Broad scholarly metadata, abstracts reconstructed from inverted indexes, fields/topics, DOI, OA links, references and related works | Publication date window; article/preprint types; newest first; maximum 100 per scan by default |
| arXiv API | Recent preprints, abstracts, categories, authors and PDF links | Submitted-date window; newest first; maximum 100 |
| Europe PMC REST API | Biomedical and life-science records, abstracts, DOI/PMID/PMCID, cited-by count and explicitly open-access PDF links | First publication date window; maximum 100 |

The default lookback is seven days. A manual run can change the window up to the code's configured maximum of 30 days and can change the per-source cap up to 100. These are API retrieval limits, not estimates of how many papers exist in those disciplines.

### Citation expansion

The engine also performs a small, bounded OpenAlex expansion. It looks for up to 12 retrieved OpenAlex parent records whose abstracts contain problem/limitation cues, takes up to three cited works per parent, and requests at most 20 distinct cited records. This helps surface older methods that may be useful for a new problem. It is a narrow citation hop, not a complete citation-graph crawl.

### Failure handling

Transient source errors (429 and selected 5xx responses) receive bounded retries and respect Retry-After when available. Permanent errors are not retried indefinitely. Source errors are retained in the output; a partial source response does not silently become a complete scan.

## 2. Normalize and deduplicate

Each record is normalized into a common structure containing, where available:

- title, publication date, authors, source and discipline/field;
- abstract and DOI/PMID/PMCID identifiers;
- stable article URL and source identifier;
- OpenAlex topics, references, related works and citation counts;
- an explicitly permitted open-access PDF URL, if the source provides one.

Records are deduplicated in priority order using DOI, PMID, then source ID or URL. The first complete record for a key is retained. This reduces the same article appearing in more than one index, although identifier gaps and metadata inconsistencies can still leave duplicates.

No missing abstract, citation, author, metric or source result is fabricated.

## 3. First inexpensive screen: does a paper contain usable text?

Problem/method extraction uses the abstract unless a selected open-access PDF has already yielded usable full text. The pipeline does not download every PDF.

Before sentence classification, text is screened for obvious extraction corruption: control characters, too few letters/words, replacement characters, or suspicious one-letter trailing fragments. This is a conservative quality guard, not a general language detector.

## 4. Find explicit unresolved-problem statements

The engine splits the text into sentences and looks for explicit problem cues. Examples include:

- remains/remain challenging or difficult;
- limitation(s), research gap, knowledge gap or open problem;
- bottleneck, insufficient or inadequate;
- unable to, cannot, fails to or failure to;
- not well understood, remains unclear or underexplored;
- selected future-work/future-research statements.

A cue is only a candidate sentence, not proof that the paper has an unresolved problem. The system also rejects several common false positives where a statistically non-significant correlation, association, difference or relationship is merely a reported result.

At most six problem sentences per paper are retained. This cap limits noisy sentence proliferation.

### Ground the problem in its own technical wording

The system maps technical concepts from the problem sentence itself. It does not simply take every topic mentioned somewhere in the abstract and attach it to a generic sentence such as “a knowledge gap remains.”

A neighbouring sentence is considered only for a small set of explicit anaphoric phrases such as “these limitations” or “this challenge.” This lets the system resolve a clearly referenced antecedent without importing unrelated background topics.

Problem statements with no grounded concept remain visible in diagnostics but cannot generate a transfer pair.

## 5. Find actual method statements

A second sentence pass looks for method/action cues such as:

- we propose, present, introduce, develop, demonstrate or apply;
- our method, approach, framework or model;
- employed, implemented, evaluated, tested, estimated or measured;
- was applied/used/implemented, or analysis using.

A method cue alone is not enough. The sentence must also contain a phrase mapped to an allowed method family. The allowlist includes families such as machine/reinforcement/graph learning, Bayesian and causal inference, control, signal processing, optimization, network science, remote sensing, geospatial analysis, finite-element methods, computational chemistry, sensor fusion, statistical modelling, psychometrics, experimental design and survey methods.

Broad subjects or materials are not accepted as methods just because a sentence says they were studied. Up to six method sentences per paper are retained. Cue sentences rejected because they do not contain an allowed method family are counted in diagnostics.

## 6. Map exact phrases to the versioned ontology

The ontology is currently version 2.7 and contains 52 named concepts. Each concept has a curated set of exact phrases and variants. Examples include:

- “deep learning” and “transfer learning” → machine learning;
- “graph neural network” and “message passing neural network” → graph learning;
- “Kalman filter” and “wavelet transform” → signal processing;
- “transfusion reaction reporting” and “transfusion safety” → hemovigilance;
- “finite element method” → finite element analysis.

Phrase matching uses word boundaries. Isolated generic words are intentionally avoided. Version 2.7 removes “systematic review” and randomized controlled trial from the statistical-modelling concept: a review type or trial design is not, by itself, a statistical modelling technique. Version 2.7 also tightens AI eligibility so a single generic title word such as “mechanisms” cannot qualify a pair; title-based alignment now requires at least two shared title terms. The ontology is not an embedding model and does not infer arbitrary semantic similarity. It is inspectable and can miss synonyms or newly emerging techniques.

## 7. Form cross-field problem-to-method pairs

The engine considers papers from different classified fields only. Same-field pairs and unclassified-field pairs are excluded from this cross-field workflow.

A pair is formed only when:

1. the first paper has an explicit problem sentence;
2. at least one technical concept is grounded in that problem sentence;
3. the second paper has a method sentence containing an allowed method family;
4. the problem and method concepts have an explicit ontology relationship.

There are two kinds of bridge:

- **Shared concept:** both statements explicitly contain phrases mapped to the same concept.
- **Curated directional method-transfer bridge:** the ontology explicitly lists the method family as a plausible method family for the problem-domain concept. This is a retrieval lead, not evidence that the method will work.

The engine stores the exact phrases on both sides, the bridge type, and the rationale. It does not infer that a method solves a problem merely because the two papers share a field, topic or generic word.

Only one candidate is retained per distinct problem-paper/method-paper pair, even if multiple sentence combinations produce it.

## 8. Rank candidates and decide whether AI review is justified

The ranking score is a transparent heuristic, not a probability. Its components include:

| Component | Maximum contribution |
|---|---:|
| Specific title/task alignment | 20 |
| Shared concrete task terms | 15 |
| Phrase-grounded ontology bridge | 35 |
| Problem/method sentence lexical alignment | 15 |
| Different research fields | 15 |
| Explicit problem and method cues | 10 |
| Both papers have an open PDF link | 5 |
| Citation-neighbour context | 12 |
| Shared OpenAlex topic context | 8 |

The total is capped at 100. Some components can overlap, so the score is a ranking aid, not a calibrated quality estimate. Citation links and shared references are context only; they are not proof of validity or novelty.

### New stricter AI-review gate

A broad shared label such as “deep learning” is not enough to spend an AI call. A candidate now needs:

- an explicit shared-concept or curated directional bridge; **and**
- at least two shared concrete task/mechanism terms, or strong title-task alignment.

Generic ML vocabulary (for example deep, learning, neural, network, model, algorithm, data, classification or framework) is excluded from the concrete task-term overlap calculation. Weak pairs can remain visible as low-priority leads, but are not sent to an AI provider.

This is designed to stop cases such as a molecular-viscosity problem being paired with an unrelated voice-conversion paper solely because both mention deep learning.

## 9. Bounded open-access full-text stage

After the initial abstract ranking, the pipeline selects distinct papers participating in the highest-ranked pairs, subject to a hard cap of five documents per run. It downloads only PDFs explicitly linked as open access by the source or arXiv. It does not bypass paywalls.

PDF handling has size and extraction limits. Scanned or malformed files can fail; when that happens, the abstract remains the evidence fallback and the failure is recorded. The system does not treat a failed PDF download as a negative scientific result.

## 10. Optional free-tier adversarial AI review

Only candidates that pass the deterministic task-specific gate can be sent to AI. The run is capped at two distinct method papers per scan to control API use. The same method paper is not repeatedly reviewed in the same small batch; multiple distinct methods for one problem may be considered.

Configured providers are tried in the documented order: Gemini free tier, Groq free plan, then OpenRouter's free router. No paid model, paid fallback or automatic billing is used. If no keys are configured, the scan still runs deterministically and reports that AI review was not configured.

The reviewer receives both papers' titles, fields, source sentences, bounded abstract/full-text excerpts, bridge evidence and task-alignment terms. It must consider:
- whether the method's inputs and outputs fit the target problem;
- mechanism, assumptions, data requirements and scale compatibility;
- strongest counterargument and hidden assumptions;
- a discriminating experiment against the target paper's baseline;
- a condition that would make the transfer fail.

The allowed outcomes are “reject” or “investigate.” “Investigate” means worth a human-led test, not proven. AI output is explicitly labelled as a hypothesis. It must not invent results, citations or novelty claims.

## 11. Citation context and novelty warnings

OpenAlex reference lists, related works, direct citation links, shared references and bounded citation-parent links are attached when available. A detected direct relationship can warn that a connection may already be known.

The absence of a link in this limited graph does **not** establish novelty. Citation metadata is incomplete, cross-source coverage is uneven, and the graph is intentionally bounded.

## 12. What the current scan can and cannot claim

The current workflow can:
- retrieve a bounded recent sample from three real public APIs;
- normalize and deduplicate source records;
- identify explicit problem/method statements in abstracts and a small number of open PDFs;
- generate phrase-grounded cross-field problem-to-method hypotheses;
- expose why a pair was generated and why it did or did not qualify for AI review;
- preserve source errors, evidence scope and uncertainty.

It cannot yet:
- search the complete global literature or hundreds of thousands of papers in one run;
- guarantee every important problem or method is detected;
- understand all implicit scientific context or equations;
- establish novelty, feasibility, causality or a real scientific discovery;
- replace expert review or controlled experiments.

## 13. What is required to scale to hundreds of thousands of papers

A real large-corpus version should be built as a separate, incremental ingestion/indexing layer rather than raising API limits and attempting an enormous one-shot scan.

Recommended scale architecture:

1. **Historical backfill by source and date partitions.** Page through source APIs with checkpointed cursors and bounded request rates. Record source coverage and license/availability metadata.
2. **Persistent normalized paper store.** Store DOI/PMID/source-ID aliases, abstract, fields, topics, publication date, references, and provenance. Upsert rather than reprocess every record.
3. **Incremental updates.** Fetch only new/changed records each day; periodically reconcile source metadata. Keep raw source payload hashes for auditability.
4. **Inverted concept index.** Index paper IDs by grounded problem concepts, method families, exact phrases and field. Retrieve only compatible candidate buckets instead of comparing every paper with every other paper.
5. **Task/mechanism retrieval.** Add a separately evaluated semantic retrieval layer only after building a labelled benchmark. Use it to retrieve candidates, not to declare transfers.
6. **Citation graph expansion on demand.** Expand around promising problem papers and method papers, with hop, page and per-run limits.
7. **Deduplicate before expensive work.** Resolve DOI/PMID/source aliases before statement extraction, PDF retrieval or AI review.
8. **Selective full text.** Fetch OA full text only for candidates surviving metadata/abstract screens. Cache extraction by content hash.
9. **AI budget scheduler.** Spend free calls only on diverse, high-evidence pairs. Track per-provider quota failures and stop cleanly when budget is unavailable.
10. **Human-labelled benchmark and calibration.** Maintain positive, negative and hard-negative pairs across fields. Measure precision/recall by domain and evidence tier before claiming the scaled system is better.

The current code has not implemented this entire scale architecture. In particular, it does not yet maintain a persistent multi-hundred-thousand-paper index or use a vector database/embedding search. Those are future upgrades, not hidden capabilities.

## 14. Latest verified scan snapshot

The latest successful scan retrieved 315 unique records:
- OpenAlex: 100
- arXiv: 100
- Europe PMC: 100
- OpenAlex citation expansion: 15

It identified 65 papers with problem statements, 24 with method statements and 27 candidate pairs before the stricter AI-review gate was added. That older snapshot had zero adversarially reviewed candidates. The next scan must be used to measure the impact of the new gate. The counts above are a dated baseline, not the result of the new version.

## Scientific integrity rule

A candidate is a question to investigate. It becomes a scientific finding only after the original papers are checked, assumptions and baselines are understood, an experiment is run, and the result survives independent scrutiny—including negative results.
