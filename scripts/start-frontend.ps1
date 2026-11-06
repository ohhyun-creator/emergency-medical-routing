$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '../frontend')
$nodeCommand = Get-Command node -ErrorAction SilentlyContinue
if ($nodeCommand) { $taskNode = $nodeCommand.Source }
else { $taskNode = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe' }
if (!(Test-Path -LiteralPath $taskNode)) { throw 'Node.js 실행 파일이 없습니다. Node.js 설치를 확인해주세요.' }
& $taskNode node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
exit $LASTEXITCODE
