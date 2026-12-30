$Root = Split-Path -Parent $PSScriptRoot
$Port = 8765
$url = "http://127.0.0.1:$Port/"

$conns = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
$procIds = $conns | Select-Object -ExpandProperty OwningProcess -Unique
foreach ($procId in $procIds) {
  if ($procId -and $procId -ne 0) {
    Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
  }
}
Start-Sleep -Seconds 1

Start-Process -WindowStyle Minimized -FilePath "python" -ArgumentList @(
  (Join-Path $PSScriptRoot "claire_server.py")
) -WorkingDirectory $PSScriptRoot
Start-Sleep -Seconds 1

Start-Process $url
Write-Host "Opened $url (server root: $Root)"
