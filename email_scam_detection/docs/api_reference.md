# Local API

The launcher supplies a random port and bearer token to the desktop. Every endpoint requires the Authorization header with the value `Bearer <session token>`. Requests and responses use JSON. Error responses contain `error.code` and `error.message`. There is no public listener or unrestricted CORS policy.

| Method | Route | Body or result |
|---|---|---|
| GET | /health | Readiness flag |
| POST | /analysis/email | email object → validated detection result |
| POST | /analysis/file | name, base64 content, optional zero-based row → email and row count |
| GET | /models | Discovered candidates and compatibility metadata |
| POST | /models/refresh | Rescan configured directories |
| POST | /models/import | Absolute path of a local model to reference |
| POST | /models/select | Discovered model path for next launch |
| GET | /models/status | Selected, active, loaded, availability, hardware, profiles |
| GET, PUT | /prompt | Read or replace text |
| POST | /prompt/reset | Restore independent default text |
| GET | /rules | Rules loaded at startup |
| POST | /benchmark/validate | CSV name and base64 content, optional columns and labels → count, distribution, preview |
| POST | /benchmark/start | Dataset plus prompt texts by filename, profiles and optional binary_mapping |
| GET | /benchmark/status | State, current experiment, attempt counts and elapsed times |
| POST | /benchmark/cancel | Request cancellation after the current attempt |
| GET | /benchmark/results | Finished experiments from the current job |
| GET, PUT | /settings | Read settings or update the theme and model directories |
| POST | /settings/reset | Restore the defaults from app.json |

An analysis request can be as small as `{"email":{"body":"Meeting tomorrow"}}`. Email also accepts sender, reply_to, recipient, subject, headers, urls and attachment metadata. Imported anchor text/target pairs use the links field. Each prediction includes a single classification, risk score, matched rule evidence, model, timing and warnings. Both the default request and the benchmark invoke the integrated analyzer.

For dataset mapping, keys in columns are canonical field names and values are source column names. Keys in labels are source label strings and values are canonical labels. Binary mapping keys cover all five canonical labels, with values positive, negative or abstain. The API takes uploaded email bytes and prompt text, so those requests never specify a backend filesystem destination. [Request definitions](../backend/contracts.py) · [Response definitions](../backend/responses.py)
