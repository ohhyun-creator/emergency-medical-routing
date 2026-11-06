$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '../frontend')
$nodeCommand = Get-Command node -ErrorAction SilentlyContinue
if ($nodeCommand) { $taskNode = $nodeCommand.Source }
else { $taskNode = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe' }
& $taskNode node_modules/typescript/bin/tsc -b
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $taskNode node_modules/vitest/vitest.mjs run
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $taskNode node_modules/vite/bin/vite.js build
exit $LASTEXITCODE
