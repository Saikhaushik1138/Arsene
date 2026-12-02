# Arsene – Scam Mail Analyzer

Arsene checks an email for signs of a scam. Paste in a message and click **Analyze email**. The app checks things like the sender’s address and the links in the message. A model called Qwen reads the email and those clues, then explains why the message looks safe or suspicious. It all runs on your Mac.

## Try it on your Mac

You’ll need an Apple Silicon Mac running macOS 13 or later. Open Terminal in the project folder (the one containing `Arsene.app`). Copy and run the commands below. They download the model once (about 2.5 GB), check that the download is complete, and open the app.

```bash
model=Arsene.app/Contents/Resources/Qwen.gguf
curl -fL --retry 3 -o "$model.download" \
  https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/1e1094e82febb22ad75c2802fc1cbc94c74f8481/Qwen3-4B-Instruct-2507-Q4_K_M.gguf &&
  echo "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597  $model.download" | shasum -a 256 -c - &&
  mv "$model.download" "$model" &&
  open Arsene.app
```

For a first test, paste this made-up email into the app and click **Analyze email**.

> Your mailbox is full. Reply with your password today or your account will be closed.

Look at the explanation to see which clues the app picked up. A higher score out of 100 means the app found more reason for concern. You can also open a TXT, EML, or MSG file to check a saved email. Next time, just double-click **Arsene.app**.

## Check a list of emails

Choose **Evaluate CSV…** and open a UTF-8 CSV file. Put each message in a column named `body` and its known category in a column named `label`, such as `SAFE` or `SCAM`. The app compares its answers with your labels so you can see where it got things right or wrong. [Evaluation guide](email_scam_detection/docs/evaluation_guide.md) · [Project results (PDF)](Arsene-email-evaluation.pdf)

## Run the Python version

The Python version lets you try different settings and save results as a CSV. After downloading the model, install Python 3.12 for Apple Silicon and run these commands from the project folder.

```bash
cd email_scam_detection
./scripts/setup_mac.sh
./scripts/run_app.sh
```

If you use Python 3.11, run `PYTHON=python3.11 ./scripts/setup_mac.sh` for the setup step. To run the tests, use `./scripts/run_tests.sh -q -rs` from the same folder. [Developer guide](email_scam_detection/docs/developer_guide.md) · [API reference](email_scam_detection/docs/api_reference.md)
