[CmdletBinding()]
param(
    [ValidateSet('core','eda','head','bench','full')][string]$Suite = 'core',
    [ValidateSet('Git','Run','Install','Check','Resume','Compare','Build','Film')][string]$Mode = 'Run',
    [string]$Root = (Join-Path $env:LOCALAPPDATA 'Beni/replay'),
    [string]$Cache,
    [string]$RunDir,
    [string]$Against,
    [switch]$Offline
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (-not [Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Use a Windows x64 PowerShell process' }
if ($Mode -eq 'Build' -and $Suite -ne 'head') { throw 'Build requires -Suite head' }
if ($Mode -eq 'Film' -and $Suite -ne 'full') { throw 'Film requires -Suite full' }
if ($Mode -in @('Resume','Compare') -and -not $RunDir) { throw 'Specify -RunDir' }
if (($Mode -eq 'Compare') -ne [bool]$Against) { throw 'Compare needs -RunDir and -Against' }
if ($Mode -in @('Git','Install','Check','Film') -and $RunDir) { throw 'Use -RunDir with Run, Build, Resume or Compare' }
$Root = [IO.Path]::GetFullPath($Root)
if (-not $Cache) { $Cache = Join-Path $Root 'cache' }
$Cache = [IO.Path]::GetFullPath($Cache)
function Get-BeniPortableZip([string]$Name, [string]$Url, [string]$ZipDigest, [string]$Entry, [string]$EntryDigest) {
    $folder = Join-Path $Root $Name
    $exe = Join-Path $folder $Entry
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        if ($Mode -in @('Check','Compare')) { throw "Missing $exe" }
        [void][IO.Directory]::CreateDirectory($Cache)
        [void][IO.Directory]::CreateDirectory($Root)
        $archive = Join-Path $Cache ([IO.Path]::GetFileName($Url))
        if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
            if ($Offline) { throw "Missing archive at $archive" }
            $item = $archive + '.' + [guid]::NewGuid().ToString('N') + '.part'
            & (Join-Path $env:SystemRoot 'System32/curl.exe') --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --retry 2 --connect-timeout 25 --speed-limit 1024 --speed-time 90 --output $item $Url
            if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $item).Hash -ne $ZipDigest) { throw "Incomplete or changed package at $item" }
            [IO.File]::Move($item,$archive)
        }
        if ((Get-FileHash -LiteralPath $archive).Hash -ne $ZipDigest) { throw "Wrong package at $archive" }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $target = Join-Path $Root ('stage-' + [guid]::NewGuid().ToString('N'))
        [IO.Compression.ZipFile]::ExtractToDirectory($archive,$target)
        if ((Get-FileHash -LiteralPath (Join-Path $target $Entry)).Hash -ne $EntryDigest) { throw "Wrong executable for $Name" }
        [IO.Directory]::Move($target,$folder)
    }
    if ((Get-FileHash -LiteralPath $exe).Hash -ne $EntryDigest) { throw "Unexpected executable at $exe" }
    return $exe
}

if ($Mode -in @('Check','Compare')) { $Offline = $true }
if ($Mode -eq 'Git' -or (Test-Path -LiteralPath (Join-Path $Root 'mingit/cmd/git.exe') -PathType Leaf)) {
    $gitExe = Get-BeniPortableZip 'mingit' 'https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/MinGit-2.56.1.2-64-bit.zip' 'e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28' 'cmd/git.exe' 'eb67dcd0f977339831558d5cbd0e8896c3b3b78eef50f707df403830e2c6e696'
    $gitCore = Join-Path $Root 'mingit/ucrt64/bin/git.exe'
    if ((Get-FileHash -LiteralPath $gitCore).Hash -ne 'e7a4965b06aa75ac8f1ed6799e19567c30a268e4f12412e748d162c04414d0f0') { throw 'Unexpected MinGit core' }
    $lfsExe = Get-BeniPortableZip 'lfs' 'https://github.com/git-lfs/git-lfs/releases/download/v3.8.1/git-lfs-windows-amd64-v3.8.1.zip' '5bb771c12b3dacc535e912d0270a010c209d4da2e63819c5918e3547c2defed9' 'git-lfs-3.8.1/git-lfs.exe' '7b38b496056a452ef1ce7df3e3b5f18ef5e252c943f754cf22bfddb59ca4db1c'
    $env:PATH = "$(Split-Path -Parent $gitExe);$(Split-Path -Parent $lfsExe);$env:PATH"
    if ($Mode -eq 'Git') {
        & $gitExe --version
        if ($LASTEXITCODE -ne 0) { throw 'MinGit failed' }
        $lfsVersion = & $gitExe lfs version
        if ($LASTEXITCODE -ne 0 -or $lfsVersion -notmatch 'git-lfs/3\.8\.1 ') { throw 'Wrong Git LFS' }
        Write-Output $lfsVersion
        Write-Output $gitExe
        Write-Output $lfsExe
        exit 0
    }
}
$uv = Get-BeniPortableZip 'uv-0.12.5' 'https://github.com/astral-sh/uv/releases/download/0.12.5/uv-x86_64-pc-windows-msvc.zip' '4c4d49d8738847d9b71ba319e49a5688c93eac0fe6204b1df24e98528dddf39a' 'uv.exe' '8da6cedef60c27ac997ebf400fbfc6d373c5b0a7ae6a299b9d52be7fe63723fb'
$python = '3.12.14'
$runtime = Join-Path $Root "runtime/cpython-$python-windows-x86_64-none/python.exe"
$env:UV_SYSTEM_CERTS = '1'
$env:UV_NO_PROGRESS = '1'
$env:UV_NO_CONFIG = '1'
$env:UV_CACHE_DIR = Join-Path $Cache 'wheels'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Root 'runtime'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = ''
if ($Offline) { $env:UV_OFFLINE = '1' }
if (-not (Test-Path -LiteralPath $runtime -PathType Leaf) -and $Mode -notin @('Check','Compare')) {
    & $uv python install $python --no-registry --no-bin
    if ($LASTEXITCODE -ne 0) { throw "Python installation failed in $Root" }
}
if (-not (Test-Path -LiteralPath $runtime -PathType Leaf)) { throw "Missing Python at $runtime" }
$opts = @('--mode', $Mode, '--suite', $Suite, '--root', $Root, '--cache', $Cache, '--uv', $uv)
if ($RunDir) { $opts += @('--run-dir', [IO.Path]::GetFullPath($RunDir)) }
if ($Against) { $opts += @('--against', [IO.Path]::GetFullPath($Against)) }
if ($Offline) { $opts += '--offline' }
& $runtime -I -B -X utf8 (Join-Path $PSScriptRoot 'engineering_setup.py') @opts
exit $LASTEXITCODE
