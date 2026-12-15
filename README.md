# SmartToken

SmartToken is a web application for analyzing a task, proposing a validated task graph, predicting token consumption, and comparing quality-first, cost-first, and balanced model routes. It supports prompt, document, and image inputs, saved reports, and English/Chinese interfaces.

The local LLM assists **task planning**. This distribution does **not execute the proposed work through the 50 candidate models**. Token counts, route quality scores, and costs are estimates; a downloaded report is a planning report, not a provider invoice or the completed requested deliverable. A quality-first route may legitimately remain Direct.

## Data terminology

The default planning workflow uses real historical records and trained ML/DL assets. Token consumption, costs and completed capability scores remain predictions or estimates; they are not provider-returned execution measurements. The reference_data service name identifies the historical-data and example API process on port 9200. Legacy demo/mock protocol identifiers are retained for compatibility with stored reports and optional test tools; they do not label the default planning data as simulated. Template-generated test answers remain test examples.

## Components

```text
SmartToken/
  frontend/                 Browser interface and bundled browser libraries
  server/                   Node HTTP server, uploads, reports, API bridge
  machine_learning/         Eight-dimension classifier and learned splitter
  deep_learning/            Token predictor, local encoder/tokenizer, training code
  optimization/             Semantic planning, validation, routing and cost calculation
  model_evaluation/         Model catalogs, reference scores, eligibility rules
  artifacts/                Frozen task splitter and 50-model registry
  config/runtime.json       Ports, immutable assets and local LLM settings
  scripts/manage.py          Service lifecycle commands
  scripts/check_environment.py
  manifest.json             Packaged file sizes and SHA-256 hashes
  docs/data-and-models.md    Dataset, training and model-score references
```

The archive contains runnable code and trained inference assets. Training data is provided through download links and reconstruction commands in the data reference. It excludes standalone development tests, generated evaluation reports, browser captures, old experiment outputs and private service credentials. A small frozen ML selection matrix remains because the classifier checks it at startup; it is an operational model asset. Historical serialized model filenames/import aliases are preserved for compatibility; modules are organized by their function.

## Hardware and software

Reference environment recorded on November 25, 2026:

| Component | Reference environment |
|---|---|
| OS | Ubuntu 22.04.1 LTS, x86-64; Linux 5.15 |
| CPU | Intel Xeon Gold 6430 host; container quota of 16 CPU cores |
| RAM | Container limit 120 GiB |
| GPU | NVIDIA RTX 4090, 24,564 MiB; driver 570.124.04 |
| Python | 3.12.16; pinned runtime dependencies in requirements-lock.txt |
| PyTorch | 2.14.1+cpu; ML/DL inference uses CPU in this release |
| Node | 24.22.1; no npm package installation required |
| Ollama | 0.40.11; qwen3:8b, approximately 5 GB |

For a practical starting configuration, allow 8 CPU cores, 32 GB RAM, at least 20 GB of free disk, and a GPU with 12 GB or more VRAM for the Ollama model. These are capacity recommendations, not a measured minimum. CPU-only Ollama can work with sufficient RAM but may exceed the semantic planner's timeout. Larger inputs and concurrent requests require more memory. The GPU is used by Ollama independently of the CPU PyTorch installation.

Use Linux directly or Ubuntu in WSL2 on Windows. Native Windows/macOS service management is not supported by the supplied launcher. Keep the project on the WSL Linux filesystem for better file access performance. Windows GPU support requires a working NVIDIA WSL driver. No provider API key is needed for planning.

## 1. Prepare a Linux environment

Run these commands inside Linux/WSL, in the extracted `SmartToken` directory. If logged in as root, omit `sudo`.

```bash
sudo apt-get update
sudo apt-get install -y curl ca-certificates unzip libgomp1 tesseract-ocr tesseract-ocr-eng tesseract-ocr-chi-sim
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv python install 3.12.16
uv venv --python 3.12.16 .venv
source .venv/bin/activate
uv pip install --python .venv/bin/python -r requirements.txt
```

The runtime lock reproduces the pretrained artifact environment. Do not silently upgrade scikit-learn, NumPy, PyTorch or Transformers when loading these checkpoints. The first installation requires Internet access to download dependencies. If an institutional package mirror lacks a pinned version, use the public index or a wheel mirror containing the exact versions.

Install Node.js 24 LTS from the official distribution. The following pins the reference version on x86-64 Linux:

```bash
mkdir -p "$HOME/.local/opt"
curl -fLO https://nodejs.org/dist/v24.22.1/node-v24.22.1-linux-x64.tar.xz
tar -xJf node-v24.22.1-linux-x64.tar.xz -C "$HOME/.local/opt"
export PATH="$HOME/.local/opt/node-v24.22.1-linux-x64/bin:$PATH"
node --version
python --version
tesseract --list-langs
```

The OCR language list must include `eng` and `chi_sim`. The repository's frontend dependencies are already bundled; `npm install` is unnecessary. Set the PATH again in future shells, or add the export to your shell profile.

## 2. Install and enable the local LLM

Generation weights are **not bundled**. The packaged tokenizer and sentence encoder are separate assets and do not replace the generation model.

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama --version
```

On a systemd host the installer usually starts Ollama. In a container or WSL shell without that service, run this in a separate terminal and leave it running:

```bash
ollama serve
```

In the project terminal:

```bash
ollama pull qwen3:8b
ollama list
curl -fsS http://127.0.0.1:11434/api/generate -H 'Content-Type: application/json' -d '{"model":"qwen3:8b","prompt":"Reply with OK.","stream":false,"think":false}'
```

`config/runtime.json` enables the semantic planner by default and points to `http://127.0.0.1:11434`, model `qwen3:8b`. Use that model to reproduce the deployed planning behavior. Another Ollama model can be configured, but its planning output and latency will differ. No cloud LLM fallback is used. If the local LLM is unavailable or emits an invalid plan, the validation/recovery path retains a valid ML/rule plan; a running webpage alone therefore does not prove that the LLM was used.

## 3. Check and start the application

```bash
source .venv/bin/activate
python scripts/manage.py check
python scripts/manage.py start
python scripts/manage.py status
python scripts/manage.py access
```

`check` validates packaged hashes, required inference files, Python syntax, installed packages, Node and OCR. It does not measure model accuracy. Startup waits for the four application services. The generated login credentials are printed by `access` and stored locally under `outputs/local-access.json`; they are not shipped in the archive. Open `http://127.0.0.1:6106` and log in with those credentials. The `outputs/` directory is created on first run for logs, saved reports and local databases.

Default loopback ports:

| Service | Port |
|---|---:|
| ML classifier/task planner | 9101 |
| Auxiliary offline API | 9200 |
| Main planning API | 9202 |
| Website | 6106 |
| Ollama, managed separately | 11434 |

If a port is occupied, stop this project's services and edit only the `ports` section of `config/runtime.json`. All four application ports must be different. This configuration file is intentionally editable and excluded from the package file inventory; trained asset hashes are still checked. Start again after editing. You can also select a Node binary explicitly:

```bash
python scripts/manage.py start --node /absolute/path/to/node
```

For a remote server, forward the web port from your own computer:

```bash
ssh -N -L 6106:127.0.0.1:6106 -p SSH_PORT USER@SERVER
```

Keep that terminal open, then visit `http://127.0.0.1:6106` locally. Replace SSH_PORT, USER and SERVER with your own connection information. A cloud platform's public web-port mapping must point to a listener reachable from that mapping; the default launcher binds to loopback, so SSH forwarding is the supported method in this package.

## 4. Exercise the workflow

Enter a prompt, optionally upload a TXT/PDF/DOCX/XLSX/CSV or image, and submit. Document/OCR contents feed analysis while the chat displays filenames. An example with a genuine dependency chain is:

> First calculate and explain the statistical results from the attached experiment data in Chinese, then translate the explanation into English.

Compare the three strategy cards. Quality-first is the initial selection. Two report cards at the bottom of the conversation provide direct Markdown/PDF downloads and detail pages: the complete conversation report preserves all messages, turns and compared routes; the selected-plan report confirms and retains only the current route, its DAG, models, tokens and estimated cost. Reports follow the current English/Chinese interface language, including translated task descriptions. Local Ollama performs display translation; source reports, numeric evidence and model identifiers remain unchanged. If translation cannot be validated, an explicit retry message appears instead of a partially translated export. Translation may take time on first use and is cached locally by the running service.

Conversation storage keeps compact references in the browser and full planning records in the authenticated server journal. Reopening a conversation restores its saved plan and selection without a new planning request. Keep the generated `outputs/task-records/` directory when moving an existing installation if those conversations are needed. A clean archive intentionally contains no user conversation history.

Split is a candidate, not a guaranteed outcome: the optimizer may prefer Direct if the predicted benefit does not justify the route. API planning diagnostics distinguish semantic planning success, cache use and fallback; inspect `outputs/service-planning.log` when investigating the LLM path. Test an unseen prompt when checking the LLM rather than relying on an existing cached plan.

Predicted costs distinguish input and output rates. References to a parent task's output add that predicted output to the receiving task's input, so that transfer is billed again at the receiving model's input rate. Historical input counts use a model-specific character/token estimator; output counts use DL prediction. Neither is a provider usage receipt. The RMB display uses the project's configured conversion; it is not a live exchange-rate feed. The historical registry stores flat rates and does not implement every provider's current long-context, cache, thinking-token or service-tier pricing rule. In particular, Gemini 2.5 Pro requests above 200,000 input tokens need a separate current-provider quotation; the displayed historical estimate can understate that cost.

## 5. Dataset and retraining

See [Data and model references](docs/data-and-models.md) for upstream dataset links, download/normalization/training commands, the separate training environment, selected checkpoint settings, and Optimization score references. The historical training population contained 630,909 records; current upstream downloads may differ. Training is optional for running the website. It writes new artifacts to `outputs/`; it does not automatically replace the shipped checkpoint. Retraining may produce different weights even with a fixed seed.

## Stop and troubleshooting

```bash
python scripts/manage.py status
python scripts/manage.py stop
```

`stop` terminates only recorded processes whose identity and working directory match this project. It does not stop Ollama or shut down the host. To restart, run `start` again.

| Symptom | Action |
|---|---|
| Missing model or hash mismatch | Re-extract the archive; keep all model folders. Do not regenerate the inventory to conceal a damaged download. |
| Python version or pickle loading error | Use the pinned Python 3.12 runtime environment and requirements lock. |
| Service fails to start | Read `outputs/service-machine_learning.log`, `service-reference_data.log`, `service-planning.log`, or `service-web.log`; check ports and available memory. |
| Semantic planner is slow or falls back | Confirm the local generation command above works, the model is already downloaded, GPU use is available, and the endpoint/model in runtime.json is correct. CPU execution can exceed the timeout. |
| Image/PDF text missing | Confirm OCR languages; scanned PDFs need OCR. Unsupported or unreadable files produce errors instead of invented text. |
| Browser cannot connect remotely | Keep the SSH tunnel open; confirm `manage.py status` and the forwarded port. |
| Dataset download or training fails | Use the separate training environment and complete raw archive hierarchy described in the data reference; confirm all 50 model identities are available. |
| Different task graph or costs | LLM output, input content, selected route and local cache can differ. The model registry is historical, not a continuously updated live-provider catalog. |

Installation references: [Ollama Linux](https://docs.ollama.com/linux), [uv installation](https://docs.astral.sh/uv/getting-started/installation/), [Node distribution](https://nodejs.org/dist/).
