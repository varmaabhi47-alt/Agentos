# Scientific Discovery Engine

A lean, evidence-first scientific research network. This repository replaces the previous Agentos Reddit application. The previous code is preserved on branch `backup/reddit-agent-before-scientific-engine`.

## First working milestone
- Discover recent research from OpenAlex and arXiv public APIs.
- Normalise papers with source URLs, authors, dates, abstracts and disciplines.
- Rank papers using transparent recency and concept-coverage triage (not scientific quality).
- Find candidate cross-field connections from mapped concepts.
- Run a sceptic pass that flags weak evidence and missing abstracts.
- Publish a source-linked dashboard snapshot.
- Run daily on GitHub Actions or manually.
- No meetings, approval chains or self-generated bureaucracy.

## Run locally
Requires Python 3.11+.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py --days 7 --limit 100
python -m unittest discover -s tests -v
```

## Dashboard
Enable GitHub Pages in Settings → Pages → Build and deployment → GitHub Actions. The Pages workflow deploys the repository root.

## Scheduled scans
The workflow `.github/workflows/research.yml` runs daily and supports manual dispatch. It commits `data/latest.json` only when changed.

## Sources
- OpenAlex Works API: https://api.openalex.org/works
- arXiv API: https://export.arxiv.org/api/query

Only metadata and abstracts are retrieved. No publisher PDFs are copied. Respect source terms, rate limits and copyright. Missing data is never fabricated.

## Scientific integrity
- Candidate connections are leads, not discoveries or proof of causation.
- Keyword overlap never establishes novelty.
- Scores are triage aids, not probabilities or scientific truth.
- Reports retain source URLs and publication metadata.
- Uncertainty and source failures remain visible.

## Anti-bureaucracy contract
1. One coordinator runs a short pipeline; specialist passes are functions, not chatty committees.
2. Activate only passes needed for the task.
3. Agents exchange compact structured records, not transcripts.
4. No approvals for reading public research or producing local reports.
5. Stop at configured source/page budgets or when no useful records remain.
6. Never create subtasks just to keep agents busy.
7. Optimise for useful verified findings, not agent count or message volume.
8. A critic must give evidence-based reasons for downgrades; no forced consensus.

## Limitations
This first build is a real-source literature ingestion and candidate-connection foundation. It does not yet read full publisher papers, run domain-specific simulations, or establish scientific novelty. Those require accessible full texts, validated datasets and specialist tools.
