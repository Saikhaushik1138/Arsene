# Arsene spam mail analyzer

Open **Arsene.app** in the workspace on an Apple Silicon Mac. Paste an email or import a TXT, EML, or MSG file, then click **Analyze email**. Arsene runs locally with the included Qwen3 4B Instruct model.

The rules examine the message, sender, headers, links and attachment metadata. Qwen receives the email and the rule findings together and returns one verdict, a 0–100 risk score and an explanation. Review the matched rules and timing alongside the verdict. Higher scores indicate greater estimated risk. The score is heuristic and has no calibrated probability interpretation.

## Evaluate labeled mail

In Arsene.app, choose **Evaluate CSV…** and open your labeled file. Use a UTF-8 CSV with `body` and `label` columns. Supported labels include SAFE, SPAM, SUSPICIOUS, PHISHING and SCAM. The native evaluator also accepts lowercase labels and `ham` for SAFE. It reports binary accuracy, precision, recall, F1, coverage and failed predictions. SPAM, PHISHING and SCAM count as positive, SAFE as negative, and SUSPICIOUS abstains.

## Python workbench

The optional workbench uses the same analyzer and adds configurable benchmarks, a confusion matrix and CSV exports. From this directory on an Apple Silicon Mac with Python 3.12 or 3.11, run:

```bash
./scripts/setup_mac.sh
./scripts/run_app.sh
```

Keep the bundled Arsene.app beside this directory so the workbench can find its model and inference runtime. In **Benchmark**, import your own UTF-8 CSV with body and label columns, then start the benchmark. **Results** shows precision, recall, F1, a confusion matrix, coverage and timing. Use representative labeled emails to measure performance on your inbox.

[Evaluation guide](docs/evaluation_guide.md) · [Model setup](docs/model_setup.md) · [Local API](docs/api_reference.md)

## Development

Rule definitions and weights are in `config/rules.json`, and rule thresholds are in `config/thresholds.json`. The native interface is in `macos/`, the Python desktop in `frontend/`, and the shared detection and inference code in `backend/`. Run `./scripts/run_tests.sh -q -rs` for the automated suite.
