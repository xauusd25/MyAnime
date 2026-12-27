# =====================================================================
#  MyAnime - Windows installer (powered by XAUUSD)
#  PowerShell 5.1+ or PowerShell 7  |  No admin rights needed
# =====================================================================
#  Install / update (paste into PowerShell):
#      irm https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.ps1 | iex
#
#  Uninstall:
#      $env:MYANIME_ACTION = 'uninstall'; irm https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.ps1 | iex
#
#  Running locally from a cloned repo?
#      powershell -ExecutionPolicy Bypass -File .\installer.ps1
#  (Plain ASCII on purpose so it works in every PowerShell encoding.)
# =====================================================================

& {
    param([string]$ActionArg)

    $ErrorActionPreference = 'Stop'
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    } catch { }

    # ------------------------------ Settings ------------------------------
    $Repo       = 'xauusd25/MyAnime'
    $Branch     = if ($env:MYANIME_BRANCH) { $env:MYANIME_BRANCH } else { 'main' }
    $AppZip     = "https://github.com/$Repo/archive/refs/heads/$Branch.zip"
    $InstallDir = Join-Path $HOME '.myanime'
    $VenvDir    = Join-Path $InstallDir 'venv'

    $Action = 'install'
    switch -Regex (([string]$ActionArg).ToLower()) {
        '^(uninstall|--uninstall|remove)$' { $Action = 'uninstall' }
        '^(update|--update)$'              { $Action = 'update' }
    }

    $env:Path = (Join-Path $HOME '.local\bin') + ';' + (Join-Path $HOME '.cargo\bin') + ';' + $env:Path

    $St = @{ Step = 0; Total = 1; Notes = (New-Object System.Collections.ArrayList) }

    function U([int]$Code) { return [string][char]$Code }

    $CHK   = U 0x2714
    $CROSS = U 0x2718
    $DOT   = U 0x25CF
    $ARROW = U 0x25B8
    $PLAY  = U 0x25B6
    $RULE  = U 0x2501
    $FULL  = U 0x2588
    $EMPTY = U 0x2591
    $BULLET = U 0x2022
    $BOLT  = U 0x26A1

    $Spinner = @('|', '/', '-', '\')
    try {
        $Spinner = @((U 0x280B), (U 0x2819), (U 0x2839), (U 0x2838), (U 0x283C), (U 0x2834), (U 0x2826), (U 0x2827), (U 0x2807), (U 0x280F))
    } catch { }

    $esc = U 27
    $UseColor = $false
    try {
        if (-not [Console]::IsOutputRedirected -and -not $env:NO_COLOR) {
            if ($env:WT_SESSION -or ($PSVersionTable.PSVersion.Major -ge 7)) { $UseColor = $true }
        }
    } catch { }

    if ($UseColor) {
        $N = "${esc}[0m"; $B = "${esc}[1m"; $R = "${esc}[38;5;203m"; $G = "${esc}[38;5;78m"
        $Y = "${esc}[38;5;220m"; $C = "${esc}[38;5;81m"; $W = "${esc}[97m"; $GRAY = "${esc}[38;5;244m"
        $BW = "${esc}[39m"
        if ($env:MYANIME_THEME -ieq 'light') {
            $BW = "${esc}[38;5;16m"
        } elseif ($env:MYANIME_THEME -ieq 'dark') {
            $BW = "${esc}[97m"
        } else {
            try {
                $bgName = [string]$Host.UI.RawUI.BackgroundColor
                if ($bgName -match '^(White|Gray|Yellow|Cyan)$') {
                    $BW = "${esc}[38;5;16m"
                } elseif ($bgName -match '^(Black|Dark)') {
                    $BW = "${esc}[97m"
                }
            } catch { }
        }
    } else {
        $N = ''; $B = ''; $R = ''; $G = ''; $Y = ''; $C = ''; $W = ''; $GRAY = ''; $BW = ''
    }

    # MYANIME logo: '#' = full block, a..f = box-drawing pieces
    $LogoEnc = @(
        '###a   ###a##a   ##a #####a ###a   ##a##a###a   ###a#######a'
        '####a ####de##a ##bf##bcc##a####a  ##d##d####a ####d##bccccf'
        '##b####b##d e####bf #######d##b##a ##d##d##b####b##d#####a  '
        '##de##bf##d  e##bf  ##bcc##d##de##a##d##d##de##bf##d##bccf  '
        '##d ecf ##d   ##d   ##d  ##d##d e####d##d##d ecf ##d#######a'
        'ecf     ecf   ecf   ecf  ecfecf  ecccfecfecf     ecfeccccccf'
    )
    $Map = @{ '#' = (U 0x2588); 'a' = (U 0x2557); 'b' = (U 0x2554); 'c' = (U 0x2550); 'd' = (U 0x2551); 'e' = (U 0x255A); 'f' = (U 0x255D) }

    function Expand-Logo([string]$Line) {
        $sb = New-Object System.Text.StringBuilder
        foreach ($ch in $Line.ToCharArray()) {
            $k = [string]$ch
            if ($Map.ContainsKey($k)) { [void]$sb.Append($Map[$k]) } else { [void]$sb.Append($k) }
        }
        return $sb.ToString()
    }

    function Get-Cols {
        try {
            $w = $Host.UI.RawUI.WindowSize.Width
            if ($w -gt 0) { return [int]$w }
        } catch { }
        return 80
    }

    function Write-Centered([string]$Text, [int]$Width, [string]$Color) {
        $pad = 0
        if ($Width -gt $Text.Length) { $pad = [int][Math]::Floor(($Width - $Text.Length) / 2) }
        Write-Host ((' ' * $pad) + $Color + $Text + $N)
    }

    function Show-Rule([int]$Width, [string]$Color) {
        Write-Host ($Color + ($RULE * $Width) + $N)
    }

    function Show-Header {
        try {
            if (-not [Console]::IsOutputRedirected) {
                if ($env:WT_SESSION) {
                    [Console]::Write("${esc}[3J${esc}[2J${esc}[H")
                } else {
                    Clear-Host
                }
            }
        } catch { try { Clear-Host } catch { } }
        $boxW = [Math]::Min(60, (Get-Cols))
        Write-Host ''
        foreach ($l in $LogoEnc) { Write-Host ($BW + (Expand-Logo $l) + $N) }
        Write-Host ''
        Write-Centered 'Never Forget Your Favorite Anime..!' $boxW ($BW + $B)
        Write-Centered ("$BOLT SarkVibez / XAUUSD  $BULLET  Windows Installer") $boxW $GRAY
        Show-Rule $boxW $GRAY
        Write-Host ''
    }

    function Format-Bar([int]$Done) {
        $width = 20
        $pct = [int][Math]::Floor($Done * 100 / $St.Total)
        $filled = [int][Math]::Floor($Done * $width / $St.Total)
        $bar = ($FULL * $filled) + ($EMPTY * ($width - $filled))
        return ("$C[$bar]$N " + ('{0,3}' -f $pct) + '%')
    }

    function Show-Done([string]$Msg) {
        $St.Step++
        Write-Host (' ' + $G + $CHK + $N + ' ' + (Format-Bar $St.Step) + '  ' + $Msg)
    }

    function Invoke-Step([string]$Msg, [scriptblock]$Work, [object[]]$WorkArgs = @()) {
        $St.Step++
        $before = $St.Step - 1
        $job = Start-Job -ScriptBlock $Work -ArgumentList $WorkArgs
        $failed = $false
        $reason = ''
        $fi = 0
        try {
            while ($job.State -eq 'Running' -or $job.State -eq 'NotStarted') {
                if (-not [Console]::IsOutputRedirected) {
                    $frame = $Spinner[$fi]
                    $fi = ($fi + 1) % $Spinner.Count
                    Write-Host -NoNewline ("`r $Y$frame$N " + (Format-Bar $before) + "  $Msg   ")
                }
                Start-Sleep -Milliseconds 100
            }
            $out = Receive-Job -Job $job -ErrorAction SilentlyContinue
            if ($job.State -ne 'Completed') {
                $failed = $true
                try { $reason = [string]$job.ChildJobs[0].JobStateInfo.Reason.Message } catch { }
                if (-not $reason -and $out) { $reason = ($out | Out-String).Trim() }
            }
        } finally {
            Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
        }

        if (-not $failed) {
            if (-not [Console]::IsOutputRedirected) { Write-Host -NoNewline "`r" }
            Write-Host (' ' + $G + $CHK + $N + ' ' + (Format-Bar $St.Step) + '  ' + $Msg + '     ')
            return
        }

        if (-not [Console]::IsOutputRedirected) { Write-Host -NoNewline "`r" }
        Write-Host (' ' + $R + $CROSS + $N + ' ' + (Format-Bar $before) + '  ' + $Msg + '     ')
        if ($reason) { Write-Host ("   " + $reason) }
        throw 'MYANIME_ABORT'
    }

    function Read-Choice {
        try {
            if (-not [Environment]::UserInteractive) { return '1' }
            $reply = Read-Host
            if ([string]::IsNullOrWhiteSpace($reply)) { return '1' }
            return $reply.Trim()
        } catch {
            return '1'
        }
    }

    function Add-UserPath([string]$BinDir) {
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        if ($null -eq $userPath) { $userPath = '' }
        $present = $false
        foreach ($p in ($userPath -split ';')) {
            if ($p -and ($p.TrimEnd('\') -ieq $BinDir.TrimEnd('\'))) { $present = $true }
        }
        if (-not $present) {
            $newPath = if ($userPath) { $BinDir + ';' + $userPath } else { $BinDir }
            [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
            [void]$St.Notes.Add("Open a new PowerShell window if 'myanime' is not recognized right away.")
        }
        $sessionHas = $false
        foreach ($p in ($env:Path -split ';')) {
            if ($p -and ($p.TrimEnd('\') -ieq $BinDir.TrimEnd('\'))) { $sessionHas = $true }
        }
        if (-not $sessionHas) { $env:Path = $BinDir + ';' + $env:Path }
    }

    function Remove-UserPath([string]$BinDir) {
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        if (-not $userPath) { return }
        $kept = @()
        foreach ($p in ($userPath -split ';')) {
            if ($p -and ($p.TrimEnd('\') -ine $BinDir.TrimEnd('\'))) { $kept += $p }
        }
        [Environment]::SetEnvironmentVariable('Path', ($kept -join ';'), 'User')
    }

    # ------------------------------ Main ----------------------------------
    $oldEnc = $null
    try {
        try { $oldEnc = [Console]::OutputEncoding; [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

        Show-Header

        if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
            Write-Host ($Y + 'This installer is for Windows. On Linux, macOS or Termux run installer.sh instead.' + $N)
            return
        }

        if ($Action -eq 'install') {
            $existing = Get-Command myanime -ErrorAction SilentlyContinue
            if ($existing) {
                Write-Host (' ' + $GRAY + $DOT + $N + ' MyAnime is already installed at ' + $W + $existing.Source + $N)
                Write-Host -NoNewline (' Choose an action: ' + $C + '[1]' + $N + ' Reinstall/Update  ' + $C + '[2]' + $N + ' Uninstall  ' + $C + '[3]' + $N + ' Exit: ')
                $choice = Read-Choice
                switch ($choice) {
                    '2' { $Action = 'uninstall' }
                    '3' { Write-Host ''; return }
                    default { $Action = 'update' }
                }
                Write-Host ''
            }
        }

        $sw = [Diagnostics.Stopwatch]::StartNew()

        if ($Action -eq 'uninstall') {
            $St.Total = 2
            $UnWork = {
                param($Dir)
                $ErrorActionPreference = 'Continue'
                if (Get-Command uv -ErrorAction SilentlyContinue) {
                    & uv tool uninstall myanime 2>&1 | ForEach-Object { "$_" }
                }
                if (Test-Path $Dir) {
                    Remove-Item -Recurse -Force $Dir -ErrorAction SilentlyContinue
                }
            }
            Invoke-Step 'Removing MyAnime installation' $UnWork @($InstallDir)
            Remove-UserPath (Join-Path $VenvDir 'Scripts')
            Show-Done 'Cleaned up PATH entry'
            Write-Host ''
            Show-Rule 48 $G
            Write-Host (' ' + $G + $CHK + $N + ' MyAnime removed successfully')
            Show-Rule 48 $G
            Write-Host ''
            Write-Host (' ' + $GRAY + 'Your saved anime list was left untouched at: ' + $N + (Join-Path $HOME 'myanime_data.json'))
            Write-Host ''
            return
        }

        # Check for local source checkout
        $PkgSpec = $AppZip
        $ScriptPath = $MyInvocation.MyCommand.Path
        if ($ScriptPath) {
            $ScriptDir = Split-Path -Parent $ScriptPath
            if ((Test-Path (Join-Path $ScriptDir 'pyproject.toml')) -and (Test-Path (Join-Path $ScriptDir 'myanime'))) {
                $PkgSpec = $ScriptDir
            }
        }

        # Prefer existing uv; otherwise check local Python 3.8+; fallback to installing uv
        $HasUv = [bool](Get-Command uv -ErrorAction SilentlyContinue)
        $HasPy = $false
        if (-not $HasUv -and (Get-Command python -ErrorAction SilentlyContinue)) {
            try {
                & python -c 'import sys, venv; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' 2>$null
                if ($LASTEXITCODE -eq 0) { $HasPy = $true }
            } catch { }
        }

        if ($HasUv) {
            $St.Total = 2
            $UvInstall = {
                param($Spec)
                $ErrorActionPreference = 'Continue'
                & uv tool install --force --reinstall "myanime @ $Spec" 2>&1 | ForEach-Object { "$_" }
                if ($LASTEXITCODE -ne 0) { throw "uv tool install failed (exit code $LASTEXITCODE)" }
            }
            Invoke-Step 'Installing MyAnime via uv' $UvInstall @($PkgSpec)
            $uvBin = ''
            try { $uvBin = ((& uv tool dir --bin) | Out-String).Trim() } catch { }
            if (-not $uvBin) { $uvBin = Join-Path $HOME '.local\bin' }
            Add-UserPath $uvBin
            Show-Done 'Command ready: myanime'
        } elseif ($HasPy) {
            $St.Total = 3
            $VenvWork = {
                param($Dir, $Venv)
                $ErrorActionPreference = 'Stop'
                if (Test-Path $Venv) { Remove-Item -Recurse -Force $Venv }
                New-Item -ItemType Directory -Path $Dir -Force | Out-Null
                & python -m venv $Venv
                if ($LASTEXITCODE -ne 0) { throw 'Failed to create virtual environment' }
            }
            $PipWork = {
                param($Venv, $Spec)
                $ErrorActionPreference = 'Continue'
                $pip = Join-Path $Venv 'Scripts\pip.exe'
                & $pip install --upgrade pip 2>&1 | ForEach-Object { "$_" }
                & $pip install --force-reinstall --no-deps $Spec 2>&1 | ForEach-Object { "$_" }
                if ($LASTEXITCODE -ne 0) { throw "pip install failed (exit code $LASTEXITCODE)" }
            }
            Invoke-Step 'Creating isolated Python environment' $VenvWork @($InstallDir, $VenvDir)
            Invoke-Step 'Installing MyAnime' $PipWork @($VenvDir, $PkgSpec)
            Add-UserPath (Join-Path $VenvDir 'Scripts')
            Show-Done 'Command ready: myanime'
        } else {
            $St.Total = 3
            $GetUv = {
                $ErrorActionPreference = 'Continue'
                $ProgressPreference = 'SilentlyContinue'
                try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }
                $env:UV_NO_MODIFY_PATH = '1'
                Invoke-RestMethod -UseBasicParsing -Uri 'https://astral.sh/uv/install.ps1' | Invoke-Expression
            }
            $UvInstall = {
                param($Spec)
                $ErrorActionPreference = 'Continue'
                $env:Path = (Join-Path $HOME '.local\bin') + ';' + (Join-Path $HOME '.cargo\bin') + ';' + $env:Path
                & uv tool install --force --reinstall --python 3.12 "myanime @ $Spec" 2>&1 | ForEach-Object { "$_" }
                if ($LASTEXITCODE -ne 0) { throw "uv tool install failed (exit code $LASTEXITCODE)" }
            }
            Invoke-Step 'Installing uv (Python manager)' $GetUv
            Invoke-Step 'Installing MyAnime via uv' $UvInstall @($PkgSpec)
            $uvBin = Join-Path $HOME '.local\bin'
            try { $uvBin = ((& uv tool dir --bin) | Out-String).Trim() } catch { }
            Add-UserPath $uvBin
            Show-Done 'Command ready: myanime'
        }

        $sw.Stop()
        $ruleW = [Math]::Min(48, (Get-Cols))
        Write-Host ''
        Show-Rule $ruleW $G
        Write-Host (' ' + $G + $CHK + $N + ' Installation completed successfully  ' + $GRAY + '(' + [int]$sw.Elapsed.TotalSeconds + 's)' + $N)
        Show-Rule $ruleW $G
        Write-Host ''
        Write-Host (' ' + $Y + $PLAY + $N + ' Start MyAnime by typing:')
        Write-Host ('   ' + $C + $B + 'myanime' + $N)
        Write-Host ''
        Write-Host (' ' + $GRAY + 'Commands:' + $N + " myanime -l  $BULLET  myanime --watched  $BULLET  myanime --watching  $BULLET  myanime -H")
        Write-Host (' ' + $GRAY + 'Data file:' + $N + ' ' + (Join-Path $HOME 'myanime_data.json'))
        Write-Host (' ' + $GRAY + 'Brand:' + $N + ' SarkVibez / XAUUSD')
        foreach ($note in $St.Notes) {
            Write-Host ''
            Write-Host (' ' + $Y + $ARROW + $N + ' ' + $note)
        }
        Write-Host ''
    } catch {
        if ($_.Exception.Message -ne 'MYANIME_ABORT') {
            Write-Host ''
            Write-Host ('Error: ' + $_.Exception.Message)
            Write-Host ''
        }
    } finally {
        if ($oldEnc) { try { [Console]::OutputEncoding = $oldEnc } catch { } }
    }
} $(if ($args.Count -gt 0) { [string]$args[0] } else { [string]$env:MYANIME_ACTION })
