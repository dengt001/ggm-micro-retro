# ASCII only. Elevated WSL setup: record feature state, then install Ubuntu.
$log = 'C:\Users\dengt\Documents\ChatGPT\gamegaer micro 刷机\wsl-install.log'
Start-Transcript -Path $log -Force | Out-Null
Write-Host "=== stage: whoami ==="
whoami
Write-Host "=== stage: wsl status ==="
wsl --status 2>&1 | Out-String | Write-Host
Write-Host "=== stage: optional features ==="
Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Windows-Subsystem-Linux | Select-Object FeatureName,State | Out-String | Write-Host
Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Select-Object FeatureName,State | Out-String | Write-Host
Write-Host "=== stage: wsl install ==="
wsl --install -d Ubuntu --no-launch 2>&1 | Out-String | Write-Host
Write-Host "=== stage: exit=$LASTEXITCODE ==="
wsl --list --verbose 2>&1 | Out-String | Write-Host
Stop-Transcript | Out-Null
