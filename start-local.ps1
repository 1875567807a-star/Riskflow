$ErrorActionPreference = "Stop"

function Get-ContentHash {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Paths
    )

    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        foreach ($path in $Paths) {
            if (-not (Test-Path $path)) {
                continue
            }
            $bytes = [System.Text.Encoding]::UTF8.GetBytes((Get-FileHash -Path $path -Algorithm SHA256).Hash)
            [void]$sha.TransformBlock($bytes, 0, $bytes.Length, $null, 0)
        }
        [void]$sha.TransformFinalBlock([byte[]]::new(0), 0, 0)
        return ([System.BitConverter]::ToString($sha.Hash) -replace "-", "").ToLowerInvariant()
    }
    finally {
        $sha.Dispose()
    }
}

function Get-EnvValue {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name
    )

    $value = [Environment]::GetEnvironmentVariable($Name, "Process")
    if (-not $value) {
        $value = [Environment]::GetEnvironmentVariable($Name, "User")
    }
    if (-not $value) {
        $value = [Environment]::GetEnvironmentVariable($Name, "Machine")
    }
    if ($null -eq $value) {
        return ""
    }
    return $value.Trim()
}

function Ensure-SecretEnv {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [Parameter(Mandatory = $true)]
        [string]$PromptText
    )

    $value = Get-EnvValue -Name $Name
    if (-not $value) {
        $value = Read-Host $PromptText
        if (-not [string]::IsNullOrWhiteSpace($value)) {
            [Environment]::SetEnvironmentVariable($Name, $value, "User")
            [Environment]::SetEnvironmentVariable($Name, $value, "Process")
            Write-Host "[config] Saved $Name to user environment."
        }
    }

    if ($null -eq $value) {
        return ""
    }
    return $value.Trim()
}

function Ensure-VenvPython {
    param(
        [Parameter(Mandatory = $true)]
        [string]$BackendDir
    )

    $venvDir = Join-Path $BackendDir ".venv"
    $pythonExe = Join-Path $venvDir "Scripts\python.exe"
    if (Test-Path $pythonExe) {
        return $pythonExe
    }

    Write-Host "[backend] Creating .venv..."
    Push-Location $BackendDir
    try {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            & py -3 -m venv .venv | Out-Host
        }
        else {
            & python -m venv .venv | Out-Host
        }
    }
    finally {
        Pop-Location
    }

    if (-not (Test-Path $pythonExe)) {
        throw "Failed to create virtual environment: $pythonExe not found."
    }
    return $pythonExe
}

function Ensure-BackendDeps {
    param(
        [Parameter(Mandatory = $true)]
        [string]$BackendDir
    )

    $requirements = Join-Path $BackendDir "requirements.txt"
    $pythonExe = Ensure-VenvPython -BackendDir $BackendDir
    $marker = Join-Path $BackendDir ".venv\.requirements.sha256"
    $currentHash = Get-ContentHash -Paths @($requirements)
    $savedHash = if (Test-Path $marker) { (Get-Content -Path $marker -TotalCount 1).Trim() } else { "" }

    if ($currentHash -ne $savedHash) {
        Write-Host "[backend] Installing Python dependencies..."
        Push-Location $BackendDir
        try {
            & $pythonExe -m pip install --disable-pip-version-check -r requirements.txt | Out-Host
        }
        finally {
            Pop-Location
        }
        if ($LASTEXITCODE -ne 0) {
            throw "Python dependency installation failed."
        }
        Set-Content -Path $marker -Value $currentHash -Encoding ascii
    }
    else {
        Write-Host "[backend] Dependencies unchanged. Skip pip install."
    }

    return $pythonExe
}

function Ensure-FrontendDeps {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FrontendDir
    )

    $packageJson = Join-Path $FrontendDir "package.json"
    $packageLock = Join-Path $FrontendDir "package-lock.json"
    $nodeModules = Join-Path $FrontendDir "node_modules"
    $marker = Join-Path $FrontendDir ".npm-deps.sha256"
    $hashInputs = @($packageJson)
    if (Test-Path $packageLock) {
        $hashInputs += $packageLock
    }
    $currentHash = Get-ContentHash -Paths $hashInputs
    $savedHash = if (Test-Path $marker) { (Get-Content -Path $marker -TotalCount 1).Trim() } else { "" }
    $needInstall = (-not (Test-Path $nodeModules)) -or ($currentHash -ne $savedHash)

    if ($needInstall) {
        Write-Host "[frontend] Installing Node dependencies..."
        Push-Location $FrontendDir
        try {
            & npm install | Out-Host
        }
        finally {
            Pop-Location
        }
        if ($LASTEXITCODE -ne 0) {
            throw "Node dependency installation failed."
        }
        Set-Content -Path $marker -Value $currentHash -Encoding ascii
    }
    else {
        Write-Host "[frontend] Dependencies unchanged. Skip npm install."
    }
}

function Normalize-WorldModelLocation {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ProjectRoot,
        [Parameter(Mandatory = $true)]
        [string]$BackendDir
    )

    $canonicalDir = Join-Path $BackendDir "models"
    $canonicalPath = Join-Path $canonicalDir "yolov8s-worldv2.pt"
    $archiveDir = Join-Path $canonicalDir "archive"
    New-Item -ItemType Directory -Path $canonicalDir -Force | Out-Null
    New-Item -ItemType Directory -Path $archiveDir -Force | Out-Null

    $candidates = @(
        @{
            Path = Join-Path $ProjectRoot "yolov8s-worldv2.pt"
            Archive = Join-Path $archiveDir "yolov8s-worldv2_root_backup.pt"
        },
        @{
            Path = Join-Path $BackendDir "yolov8s-worldv2.pt"
            Archive = Join-Path $archiveDir "yolov8s-worldv2_backend_root_backup.pt"
        }
    )

    foreach ($candidate in $candidates) {
        $path = $candidate.Path
        if (-not (Test-Path $path)) {
            continue
        }
        if (-not (Test-Path $canonicalPath)) {
            Move-Item -Path $path -Destination $canonicalPath -Force
            Write-Host "[cleanup] Moved yolov8s-worldv2.pt to backend\models."
            continue
        }
        Move-Item -Path $path -Destination $candidate.Archive -Force
        Write-Host "[cleanup] Archived duplicate model file: $path"
    }

    return $canonicalPath
}

function Stop-StaleProcesses {
    param(
        [int]$BackendPort,
        [int]$FrontendPort
    )

    $backendPattern = "*uvicorn main:app*"
    $frontendPattern = "*vite*--port $FrontendPort*"
    $portPids = @()

    foreach ($port in @($BackendPort, $FrontendPort)) {
        try {
            $portPids += Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction Stop | Select-Object -ExpandProperty OwningProcess
        }
        catch {
        }
    }

    $portPids = $portPids | Where-Object { $_ -and $_ -ne $PID } | Select-Object -Unique

    $stale = Get-CimInstance Win32_Process | Where-Object {
        $_.ProcessId -ne $PID -and (
            $_.ProcessId -in $portPids -or
            $_.CommandLine -like $backendPattern -or
            $_.CommandLine -like $frontendPattern
        )
    }

    foreach ($proc in $stale) {
        try {
            Stop-Process -Id $proc.ProcessId -Force -ErrorAction Stop
            Write-Host ("[cleanup] Stopped stale process PID={0}" -f $proc.ProcessId)
        }
        catch {
            Write-Host ("[cleanup] Failed to stop PID={0}: {1}" -f $proc.ProcessId, $_.Exception.Message)
        }
    }
}

function Wait-UrlReady {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Url,
        [int]$TimeoutSec = 60
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $res = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($res.StatusCode -ge 200 -and $res.StatusCode -lt 500) {
                return $true
            }
        }
        catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $projectRoot "backend"
$frontendDir = Join-Path $projectRoot "frontend"
$backendPort = 8000
$frontendPort = 5174
$frontendOrigin = "http://127.0.0.1:$frontendPort"
$backendHealthUrl = "http://127.0.0.1:$backendPort/api/health"

$worldModelPath = Normalize-WorldModelLocation -ProjectRoot $projectRoot -BackendDir $backendDir
$doubaoApiKey = Ensure-SecretEnv -Name "DOUBAO_API_KEY" -PromptText "Enter DOUBAO_API_KEY once (press Enter to skip)"
$doubaoModel = Get-EnvValue -Name "DOUBAO_VLM_MODEL"
$doubaoEndpoint = Get-EnvValue -Name "DOUBAO_VLM_ENDPOINT"

if ($doubaoApiKey -and -not $doubaoModel) {
    Write-Host "[config] DOUBAO_API_KEY is set, but DOUBAO_VLM_MODEL is empty."
    Write-Host "[config] To enable Doubao vision review, create a visual endpoint in Ark and save its endpoint ID (ep-xxxx) into DOUBAO_VLM_MODEL."
}

$pythonExe = Ensure-BackendDeps -BackendDir $backendDir
Ensure-FrontendDeps -FrontendDir $frontendDir
Stop-StaleProcesses -BackendPort $backendPort -FrontendPort $frontendPort

$env:FRONTEND_ORIGIN = $frontendOrigin
$env:YOLO_WORLD_MODEL_PATH = $worldModelPath
if ($doubaoApiKey) {
    $env:DOUBAO_API_KEY = $doubaoApiKey
}
if ($doubaoModel) {
    $env:DOUBAO_VLM_MODEL = $doubaoModel
}
if ($doubaoEndpoint) {
    $env:DOUBAO_VLM_ENDPOINT = $doubaoEndpoint
}

Write-Host "[start] Launching backend and frontend in background..."
$backendProc = Start-Process -FilePath $pythonExe `
    -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "$backendPort") `
    -WorkingDirectory $backendDir `
    -WindowStyle Hidden `
    -PassThru

$frontendProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList @("/d", "/c", "npm run dev -- --host 0.0.0.0 --port $frontendPort") `
    -WorkingDirectory $frontendDir `
    -WindowStyle Hidden `
    -PassThru

$backendReady = Wait-UrlReady -Url $backendHealthUrl -TimeoutSec 45
$frontendReady = Wait-UrlReady -Url $frontendOrigin -TimeoutSec 45

if (-not $backendReady) {
    Write-Host "[error] Backend failed to start on port $backendPort."
    if ($backendProc) {
        try {
            Write-Host ("[error] Backend process state: HasExited={0}, ExitCode={1}" -f $backendProc.HasExited, $backendProc.ExitCode)
        }
        catch {
        }
    }
    exit 1
}

if (-not $frontendReady) {
    Write-Host "[error] Frontend failed to start on port $frontendPort."
    if ($frontendProc) {
        try {
            Write-Host ("[error] Frontend process state: HasExited={0}, ExitCode={1}" -f $frontendProc.HasExited, $frontendProc.ExitCode)
        }
        catch {
        }
    }
    exit 1
}

Write-Host "[start] Services ready. Opening browser..."
Start-Process $frontendOrigin
