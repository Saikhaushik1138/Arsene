# Architecture and maintenance

```mermaid
flowchart LR
    Native[SwiftUI app] -->|Bundled helper| Rules
    UI[PySide6 desktop] -->|Authenticated loopback HTTP| API[FastAPI]
    API --> Parse[File parsers and preprocessing]
    Parse --> UI
    API --> Service[Sequential analysis service]
    API --> Bench[In-memory benchmark runner]
    Bench --> Service
    Service --> Rules[Rule engine]
    Rules -->|Rule evidence and email| Adapter[Local Qwen inference]
    Adapter --> Validate[Prediction schema]
    Validate --> API
    Validate --> Native
    Bench --> Metrics[Metrics and timing]
    Metrics --> UI
    UI -->|Explicit export| CSV[Local CSV files]
```

## Trace one email

The SwiftUI app passes a selected file path to its bundled helper. The Python desktop uploads the bytes and basename to its local backend. The backend parses them in memory and returns editable fields and metadata. HTML parsing extracts text and anchor destinations. A user action sends the edited fields to the analysis endpoint. A lock around the analysis pipeline prevents concurrent email inference. The client uses Qt thread-pool tasks so paint events and navigation continue during requests.

The launcher reserves an ephemeral IPv4 loopback socket and passes its descriptor to the backend child. A random bearer token authenticates even the health check. The child also watches its parent's pipe for closure. Explicit shutdown signals it, waits and terminates it if necessary. Preferences, configuration and the editable prompt are the only application-managed persistent data. Explicit exports are controlled by the user. Clearing memory has no forensic erasure guarantee.

## Change the rules

Every entry in `config/rules.json` has a unique ID, risk weight, evidence group, classification target when applicable and weight rationale. Content rules use case-insensitive patterns across normalized subject and body. Offline sender, header, URL and attachment predicates live in `backend/detection/metadata.py` and emit IDs recognized by the configuration. Add a focused test for each new predicate.

The strongest matching weight in each group contributes to risk. Repeated links and related rules within a group cannot inflate its contribution. The preliminary rule score is capped at 100. At the initial threshold of 12 the result becomes suspicious. A specific class needs at least 40 points, two distinct groups and some class-specific evidence. The class with the strongest sum of grouped target evidence wins. Exact ties follow PHISHING, SCAM, SPAM in that order. Generic technical anomalies can support risk without selecting a malicious class. The model reviews these heuristic findings in the context of the email and assigns the displayed verdict and score.

## Change inference

`backend/llm/discovery.py` reads bounded metadata without mapping tensor weights. The native app and workbench run Qwen through a local llama-completion subprocess. The prompt includes email content and rule findings. Schema-constrained JSON provides the final classification, score and explanation. Matched indicators and metadata evidence come from the rules. Both interfaces report inference errors when the model cannot produce a valid response.
