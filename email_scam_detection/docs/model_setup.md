# Local Qwen setup

Arsene.app includes the Qwen3 4B Instruct 2507 quantized weights and a CPU build of llama-completion for Apple Silicon. The Python workbench uses the same bundled weights and executable. Keep Arsene.app alongside the project folder when running the workbench from source. The default `models/` directory setting includes the bundled model in discovery.

For an alternate compatible Qwen GGUF, add the file in **Model Manager**, select it, and restart the workbench. The selected model must be readable and the executable must be available. A failed inference produces an error for that email. Benchmarks count these errors in the failure rate.
