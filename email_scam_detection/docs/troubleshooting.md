# Troubleshooting

| Symptom | Action |
|---|---|
| PySide6 or another import is missing | Run the setup script with network access, then use the project's launch script. Check `.venv/bin/python -m pip check`. |
| Backend cannot start | Confirm the process may bind to 127.0.0.1. The app chooses an available port. A restrictive application sandbox can prohibit binding entirely. |
| Model entry is unavailable | Check the configured directory and permissions, refresh the list and inspect compatibility. Select a compatible entry and restart. |
| Inference runtime is missing | Verify Arsene.app is present beside the source project and contains Contents/Resources/llama-completion. |
| Memory error | Close other memory-intensive applications and retry the email. |
| Invalid model output | Inspect the experiment prompt and output schema. Failures are explicit and contribute to the reported failure rate. |
| Dataset rejected | Use UTF-8 CSV, map required columns, inspect the row identified by validation and remove duplicate records. |
| Metrics are unavailable | Inspect valid predictions, class supports, failures and abstentions. An undefined denominator produces an unavailable metric. |
| Data disappeared after closing | Individual and benchmark results live in memory. Use the explicit CSV export before closing or starting a replacement benchmark. |

The default installation targets macOS on Apple Silicon. Model initialization and actual throughput depend on the weights, available unified memory, native backend and hardware. For a smoke test after setup, disconnect internet access, launch the desktop, analyse a short message, evaluate a labeled CSV and close the application.
