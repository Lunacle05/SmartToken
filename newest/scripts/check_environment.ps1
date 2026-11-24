$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = if ($env:SMARTTOKEN_PYTHON) { $env:SMARTTOKEN_PYTHON } else { Join-Path $root ".venv\Scripts\python.exe" }
$node = if ($env:SMARTTOKEN_NODE) { $env:SMARTTOKEN_NODE } else { "node" }

$checks = [ordered]@{
  python = (Test-Path $python)
  node = [bool](Get-Command $node -ErrorAction SilentlyContinue)
  ly_encoder = (Test-Path (Join-Path $root "ly\data\models\task_classifier\sentence_transformer_active_learning_targeted_v1\embedding_model\model.safetensors"))
  llc_encoder = (Test-Path (Join-Path $root "llc\artifacts\encoder\model.safetensors"))
  qwen_tokenizer = (Test-Path (Join-Path $root "llc\artifacts\qwen-tokenizer\tokenizer.json"))
  llc_labels_predictor = (Test-Path (Join-Path $root "llc\artifacts\token_predictor\labels\model.pt"))
  llc_no_labels_predictor = (Test-Path (Join-Path $root "llc\artifacts\token_predictor\no-labels\model.pt"))
  syh_demo_bundle = (Test-Path (Join-Path $root "syh\data\offline\bundle.json"))
}

if ($checks.python) {
  $checks.python_version = (& $python --version) -join " "
}
if ($checks.node) {
  $checks.node_version = (& $node --version) -join " "
}

$checks | ConvertTo-Json -Depth 3
