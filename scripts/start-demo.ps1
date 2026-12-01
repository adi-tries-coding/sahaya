# Start Sahaya for a laptop demo. Does not touch port 3000.
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

function Port-Open([int]$Port) {
  return [bool](netstat -ano | findstr "LISTENING" | findstr ":$Port ")
}

foreach ($name in @(
  "LLM_PROVIDER",
  "APP_ENV",
  "LOAD_ASR_WEIGHTS",
  "LOAD_TTS",
  "LOAD_INDIC_WEIGHTS",
  "ASR_MODEL_PATH",
  "GENERATION_PATH"
)) {
  Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
$env:LLM_PROVIDER = "ollama"
$env:APP_ENV = "development"

if (-not (Port-Open 11434)) {
  Write-Host "Starting Ollama..."
  Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Minimized
  Start-Sleep -Seconds 2
}

if (-not (Port-Open 8000)) {
  Write-Host "Starting API on 8000..."
  Start-Process -FilePath "python" -ArgumentList "-m","backend.main" -WorkingDirectory $Root -WindowStyle Minimized
} else {
  Write-Host "API already on 8000."
}

if (-not (Port-Open 3001)) {
  Write-Host "Starting site on 3001..."
  Start-Process -FilePath "npm" -ArgumentList "run","dev:3001" -WorkingDirectory (Join-Path $Root "frontend") -WindowStyle Minimized
} else {
  Write-Host "Site already on 3001."
}

Write-Host "Open http://localhost:3001"
