# Arsene

Arsene analyzes email locally on an Apple Silicon Mac. Paste a message or open a TXT, EML, or MSG file to see a verdict, a 0–100 risk score, and an explanation. The detector combines rules for headers, sender details, links, and attachments with Qwen3-4B-Instruct-2507. The risk score is a heuristic.

## Run the Mac app

From the repository root, download the model once (about 2.5 GB), verify its checksum, and launch Arsene. The native app includes the inference runtime.

```bash
model=Arsene.app/Contents/Resources/Qwen.gguf
curl -fL --retry 3 -o "$model.download" \
  https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/1e1094e82febb22ad75c2802fc1cbc94c74f8481/Qwen3-4B-Instruct-2507-Q4_K_M.gguf &&
  echo "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597  $model.download" | shasum -a 256 -c - &&
  mv "$model.download" "$model" &&
  open Arsene.app
```

Click **Analyze email** to review one message. To measure performance across a dataset, choose **Evaluate CSV…** and select a UTF-8 file with `body` and `label` columns. The evaluator reports coverage and failed predictions alongside precision, recall, and F1. [Evaluation guide](email_scam_detection/docs/evaluation_guide.md) · [Evaluation report (PDF)](Arsene-email-evaluation.pdf)

## Run the Python workbench

The workbench adds configurable benchmarks, a confusion matrix, and CSV export. Install native arm64 Python 3.12, complete the model download above, and run these commands from the repository root. For Python 3.11, prefix the setup command with `PYTHON=python3.11`.

```bash
cd email_scam_detection
./scripts/setup_mac.sh
./scripts/run_app.sh
```

Run `./scripts/run_tests.sh -q -rs` from the same directory to execute the tests. The Swift interface lives in `macos/`, the Python desktop in `frontend/`, and the analyzer in `backend/`. [Developer guide](email_scam_detection/docs/developer_guide.md) · [API reference](email_scam_detection/docs/api_reference.md)
