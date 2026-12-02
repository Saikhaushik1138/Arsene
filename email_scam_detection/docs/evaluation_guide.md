# Research evaluation

## Prepare data

Use UTF-8 CSV with one header row and one record per email. Required fields are body and label. Optional fields include id, sender, reply_to, recipient, subject, headers, urls and attachments. Structured metadata cells contain JSON objects or arrays, quoted according to CSV rules. The loader rejects invalid encodings, unknown labels, missing bodies, duplicate IDs and duplicate structured emails. The file limit is 4 MiB with up to 10,000 records. Use canonical labels or supply an explicit mapping. For example, map an original label of "legitimate" to SAFE only if the dataset's labelling definition supports that choice.

Each selected prompt and profile evaluates the combined rules and Qwen analyzer on the same ordered records. All attempts run sequentially. A failed attempt records an error code. Cancellation preserves completed attempts and reports the remaining count. Starting another benchmark replaces the current in-memory result set. Export first if you need to keep it.

## Read the metrics

- **Binary evaluation** treats SPAM, PHISHING and SCAM as positive and SAFE as negative. SUSPICIOUS on either side abstains. Select **Binary evaluation mapping** on the Benchmark page to assign an alternative group to each class. The start endpoint accepts the same mapping. Store that mapping with every comparison.
- **Coverage** is the number of successful non-abstaining pairs divided by attempted records. Failure rate divides failures by attempts. The cancelled remainder appears separately.
- **Precision** asks how often a positive prediction is correct. **Recall** asks how much of the positive class was found. **FPR** measures positive predictions among actual negatives. **FNR** measures missed positives among actual positives. F1 combines precision and recall. MCC measures agreement across the contingency table and can be negative.
- **Multiclass analysis** includes successful SUSPICIOUS predictions as an ordinary fifth class. The confusion matrix uses rows for actual labels and columns for predictions. Per-class FPR and FNR use one class versus the other four. Macro means average defined class metrics. Weighted means use support among classes for which that metric is defined. Zero denominators produce unavailable values, shown as blank CSV cells. Failures have no predicted class.
- **Timing** measures elapsed analysis time, including rule evaluation and local inference. Successful attempts supply mean, median, range, population standard deviation and 95th percentile. Experiment duration also includes setup and failure handling.

## Reproduce an experiment

Keep the prediction, matrix, aggregate metric, timing and configuration CSVs together. Join them by experiment ID. Configuration records identify the dataset, rules, thresholds, prompt, profile, runtime versions, hardware setting and model when available. File identities use SHA-256. The model hash is cached by file identity within a session. Preserve the original inputs and avoid changing files mid-run. Fixed seed and temperature cannot ensure bit-identical results across hardware and library builds.

Use separate development and held-out evaluation data. Freeze the rules, thresholds, prompts and profiles before evaluating held-out data. Record class support, abstentions, failures and coverage alongside scores.
