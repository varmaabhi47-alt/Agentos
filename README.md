# Scientific Discovery Engine

A lean, evidence-first scientific research network. This repository replaces the previous Agentos Reddit application. The previous code is preserved on branch `backup/reddit-agent-before-scientific-engine`.

## First working milestone
- Discover recent research from OpenAlex, arXiv and Europe PMC public APIs.
- Use Europe PMC's life-science abstracts and only explicitly Open Access PDF links, with DOI/PMID deduplication.
- Normalise papers with source URLs, authors, dates, abstracts and disciplines.
- Rank papers using transparent recency and concept-coverage triage (not scientific quality).
- Extract problem/limitation statements and methods, then identify cross-field problem-to-method hypotheses.
- Read a bounded number of openly linked PDFs per scan where possible; fall back to abstracts when full text is unavailable.
- Optionally assess candidate mechanisms, risks and experiments with free-tier AI providers.
- Run a sceptic pass that flags weak evidence and missing abstracts.
- Publish a source-linked dashboard snapshot.
- Run daily on GitHub Actions, on code changes, or manually.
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

## Enable the dashboard once
1. Open repository Settings → Pages.
2. Under Build and deployment, select **GitHub Actions**.
3. Open Actions → Deploy scientific discovery dashboard → Run workflow.
4. The dashboard will be published at the GitHub Pages URL shown by the deployment.

The GitHub connection can push code but does not have permission to create the Pages site automatically. The deployment workflow is therefore manual until Pages is enabled.

## Automated research
The `.github/workflows/research.yml` workflow runs on relevant code changes, daily at 02:17 UTC, and manually. It commits `data/latest.json` only when the snapshot changes.

### Optional zero-cost AI providers

Add either or both keys under repository **Settings → Secrets and variables → Actions → New repository secret**:
- `GEMINI_API_KEY` — receives the single strongest eligible cross-paper connection in each scan.
- `GROQ_API_KEY` — reviews the remaining eligible connections. If Gemini is not configured or its request fails, Groq may review that strongest pair instead.

The review budget remains capped at two distinct method papers per scan. Candidate ranking is deterministic and evidence-gated before provider routing. Only free-tier Gemini and Groq endpoints/models are used; there is no OpenRouter, paid model, paid fallback, automatic billing, or plan upgrade. Provider free-tier availability and quotas can change. AI output is always labelled as a hypothesis, never as a verified scientific result.

## How paper selection works

The complete, auditable explanation of source retrieval, deduplication, problem/method extraction, ontology matching, cross-field candidate generation, ranking, AI-review gating, evidence limits and the roadmap to hundreds of thousands of papers is in [How the Research Selection Pipeline Works](docs/RESEARCH_SELECTION_METHOD.md).

**Coverage honesty:** the current scan is a bounded recent sample (default up to 100 records per source across OpenAlex, arXiv and Europe PMC, plus up to 20 citation-expanded records). It is not yet a comprehensive global-corpus search.

## Sources
- OpenAlex Works API: https://api.openalex.org/works
- arXiv API: https://export.arxiv.org/api/query
- Europe PMC REST API: https://www.ebi.ac.uk/europepmc/webservices/rest/search (public keyless search; article-level reuse licences still apply)

The scan may retrieve up to five openly linked PDFs per run for text extraction; it does not bypass paywalls or copy PDFs into the repository. Abstracts are used when full text is unavailable. Respect source terms, rate limits and copyright. Missing data is never fabricated.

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
This build is a real-source literature ingestion and hypothesis-generation foundation. PDF extraction is bounded and may fail for scanned or malformed documents. It does not run domain-specific simulations or establish scientific novelty. Those require validated datasets, experiments and specialist tools.
