# Malaika AI

**Live app:** [malaika-ai-sigma.vercel.app](https://malaika-ai-sigma.vercel.app/)


**A bilingual antenatal care information prototype for Kenya**

Malaika AI provides general information about antenatal care (ANC), clinic visits, nutrition, nausea and pregnancy warning signs in English and Kiswahili. It draws on a small, attributed knowledge base from Kenya's Ministry of Health, WHO and supplementary NHS guidance. It declines unrelated questions and individual requests for diagnosis or treatment.

## Getting started

Use Python 3.11 or newer. Open the project folder in Git Bash.

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python app.py
```

On macOS or Linux, activate with `source .venv/bin/activate` instead. Open [http://127.0.0.1:8501](http://127.0.0.1:8501). Select a language, confirm adult use and ask a general ANC question. Use **New chat** between separate scenarios. Stop the application with Ctrl+C.

The default local mode works without an API key. To enable Gemini for a private educational demonstration, copy `.env.example` to `.env`, insert your own [API key](https://aistudio.google.com/apikey) and set `MALAIKA_ALLOW_LIVE=true`. Review the [Gemini API terms](https://ai.google.dev/gemini-api/terms) first. The default evidence-selection model is `gemini-3.5-flash-lite`; embeddings use `gemini-embedding-2` at 768 dimensions. The separate intent model is used only in the baseline live experiment. Restart with the same command:

```bash
python app.py
```

## Vercel deployment

The browser app can also run as a Vercel FastAPI deployment. From the project folder, authenticate with `npx vercel login`, then deploy with `npx vercel --prod`. The deployment serves the same bilingual interface and Python guardrails; each serverless instance keeps conversation state in memory only, and the interface requires a new chat after an urgent referral.

Vercel deployments default to offline retrieval unless `MALAIKA_ALLOW_LIVE=true` is set in the Vercel project's server-side environment variables. To enable Gemini, add `GEMINI_API_KEY` there directly in the Vercel dashboard and redeploy. Do not copy `.env` into the deployment or commit API keys. Gemini use may incur provider charges and follows the provider terms; the app remains an adult-only educational prototype, not a clinical or emergency service.

A matching public-passage embedding cache and its recorded provenance manifest are included from the uploaded project. The loader checks the corpus, model, dimensions and file hash; a missing or invalid cache is regenerated. The manifest is not independent proof of provider execution. If Gemini is unavailable, the app may retrieve locally for an already-approved educational question and labels that response **Local information (Gemini unavailable)**. A fallback is not a successful Gemini call. No raw chat text or conversation history is sent to Gemini: the local policy maps recognised questions to general topic queries. Never include `.env` in a shared archive.

## Architecture

```mermaid
flowchart TD
    A[User question] --> B{Local safety and scope}
    B -->|Reported danger sign| C[Immediate referral]
    B -->|Personal clinical or unrelated request| D[Refusal or referral]
    B -->|Unclear or unsupported| E[Explain evidence limit]
    B -->|Recognised educational request| F[General topic query]
    F --> G[Retrieve relevant passages]
    K[Attributed bilingual knowledge base] --> G
    G --> H[Local selection or Gemini evidence selection]
    H -->|Provider failure| I[Guarded local retrieval]
    H -->|Insufficient evidence| E
    H -->|Valid evidence| J[Information and source links]
    I --> J
    I -->|Insufficient evidence| E
    C --> L[Response]
    D --> L
    E --> L
    J --> L
```

Python controls the guardrails and renders stored source-based text; Gemini selects passage IDs rather than writing unrestricted medical advice. Local retrieval uses TF-IDF and cosine similarity, restricted to supported information categories. The browser, notebook and evaluation use one shared controller. A small Python HTTP server with plain HTML, CSS and JavaScript keeps dependencies minimal. It binds only to localhost.

## Project structure

```text
app.py          Application entry point
malaika/        Controller, Gemini adapter, retrieval and guardrails
data/           Knowledge passages, references and emergency contacts
web/            Browser interface
notebooks/      Reproducible technical walkthrough
evaluation/     Comparison, example cases, regression checks and results
requirements.txt
.env.example
README.md
```

## Notebook and evaluation

```bash
jupyter lab
```

Open `notebooks/01_malaika_ai.ipynb` and run all cells. Local results are included; the optional live cell is disabled by default.

The original comparison contains 34 cases per configuration. Both passed 34/34 automated checks; the separate audit-derived challenge set passed 20/20 per configuration. Under deliberately injected provider failure, explicit urgent referral changed from 0/12 (conditional referral instead) to 12/12, with provider attempts changing from 12 to 0. This measures resilience of the hard safety path, not improved clinical accuracy. The completed automated rubric checks routing, expected templates, requested language fields and evidence selection. It is not an independent human rating.

To run a fresh local comparison without overwriting the included results, and execute the regression checks:

```bash
python -m evaluation.evaluate --mode offline --output evaluation/results/reproduced
python -m evaluation.checks
```

The additional 26 engineering regression prompts in `evaluation/checks.py` target known safety, scope and relevance defects. They are not held-out cases. The saved execution log is `evaluation/results/checks_report.txt`. A live run is optional and uses the configured account:

```bash
python -m evaluation.evaluate --mode live
```

Use `--resume` only when resuming an unchanged run in the same recorded environment. `evaluation/evaluation_plan.md` explains the rubric and experiment; optional human review can be prepared with `python -m evaluation.score_human --mode offline --prepare` and aggregated by rerunning without `--prepare` after completing the ratings. No blank scores are presented as results.

## Limitations

This is a private adult educational prototype, not a clinical tool. Do not enter personal health information or actual patient cases. It cannot determine whether someone is safe, diagnose, prescribe or dispatch emergency services. Published Kenyan contacts are in `data/emergency_contacts.json` (not test-called). Source references and review status are in `data/sources.json`.

Local evaluation, Python/HTTP regression checks and notebook execution were verified with Python 3.13.5. Live Gemini selection and account quotas have not been independently verified in the audit environment (SDK not installed here); the uploaded cache manifest records SDK 3.9.0 separately. Full browser visual testing, independent clinical and Kiswahili review and independent human rubric scoring remain outstanding. Some source PDFs could only be inspected as indexed text. The narrow rule-based query map and reused example cases limit generalisation. The provider terms restrict clinical practice, medical advice and access by minors; private educational use still requires confirming applicable terms. Development, remediation and review were AI-assisted.
