# Working on the source

Start with a small rule change and run `./scripts/run_tests.sh -q`. The main entry points are:

| Module | What to change here |
| --- | --- |
| backend/schemas.py | Email fields, attachment metadata, strict LLM prediction and analysis result types |
| backend/contracts.py and responses.py | JSON accepted and returned by the API |
| backend/parsers/mail.py and msg_parser.py | Format dispatch, MIME structure and selected Outlook property streams |
| backend/parsers/preprocess.py | Passive HTML and URL extraction, Unicode and whitespace normalization |
| backend/detection/rules.py and metadata.py | Grouped scoring and metadata predicates |
| backend/detection/analyzer.py and backend/llm/completion.py | Shared analysis flow, bounded rule-informed prompts, local Qwen process and validated verdict |
| backend/evaluation/runner.py | Experiment order, progress, cancellation and reproducibility |
| backend/evaluation/metrics.py | Confusion counts, undefined rates, latency summaries |
| frontend/window.py and frontend/pages/ | Navigation and page-specific controls |
| frontend/worker.py and api_client.py | Background HTTP and main-thread updates |

## Add or change a rule

Add a definition with a unique ID in rules.json. For subject/body analysis, supply a bounded regular expression; for a metadata rule, make the matching function yield that ID and passive evidence. Assign a group shared by correlated signals. A target of null contributes generic risk. A target of PHISHING, SCAM or SPAM contributes class-specific evidence. Set the initial weight and explain it in the rationale. Exercise positive, benign and repeated-indicator examples before evaluating on held-out mail.

## Change a profile or an adapter

Add a named profile in model.json with a fixed temperature and output limit that fits the shared context. The Benchmark page obtains profile names from the backend. The shared analyzer runs the rules once and passes their findings into the Qwen prompt for each profile. Update the shared analyzer when changing how the native app and workbench combine rule evidence and model output.

## Verify a change

Use a labeled CSV to check import, classification and export. Review class counts, failures and matrix totals. The system prompt tests use untrusted email content, and mocked model tests exercise validation without weights. Run the workbench benchmark with the bundled CLI and local weights to exercise real inference.
