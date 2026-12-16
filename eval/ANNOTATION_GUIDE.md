# Human-labelled benchmark annotation guide

Benchmark schema: one JSON object per line in benchmark_pairs.jsonl.

Required fields:
- id: stable unique label ID
- label: true_transfer, false_positive, or hard_negative
- field_pair: "Problem field -> Method field"
- papers: exactly two source-grounded paper records with title, url, field and abstract
- label_provenance: annotator/date or adjudication reference

## Label definitions

- true_transfer: the method has a specific, technically plausible mechanism for addressing the stated bottleneck, supported by the supplied paper text. Do not label a pair positive merely because the papers share an ontology term.
- false_positive: an apparently related pair whose mechanism, inputs/outputs, target or assumptions do not fit. The antibody-viscosity versus spatial voice-conversion pair is a required hard false-positive.
- hard_negative: a tempting lexical/ontology overlap that should not form a scientifically meaningful transfer.

Two independent reviewers should label each pair. Disagreements should be adjudicated and retained with provenance outside the model-generated output. Include diverse fields, evidence tiers, structural abstractions, and both accepted and rejected gate cases. Target 50–100 adjudicated pairs before reporting aggregate precision/recall as representative.

The checked-in seed examples are provisional regression fixtures, not a human gold set. Do not silently convert them into human labels.
