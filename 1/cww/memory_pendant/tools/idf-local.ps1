[CmdletBinding(PositionalBinding = $false)]
param(
    [int] $NinjaJobs = 0,
    [string] $NinjaBuildDir,
    [switch] $NoCcache,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $IdfArgs
)

$projectRoot = Split-Path -Parent $PSScriptRoot
if ($projectRoot -ne "D:\SYB\1\cww\memory_pendant") {
    throw "Refusing to run outside D:\SYB\1\cww\memory_pendant (actual: $projectRoot)"
}

$env:IDF_PATH = "D:\AI\espressif\esp-idf-v5.4.4"
# Existing tools are reused read-only. Never run install scripts through this wrapper.
$env:IDF_TOOLS_PATH = "C:\Users\hnn\.espressif"
$env:IDF_PYTHON_ENV_PATH = "$projectRoot\.venv"
$env:IDF_COMPONENT_CACHE_PATH = "$projectRoot\.cache\component-manager"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPYCACHEPREFIX = "$projectRoot\.cache\pycache"
$env:PYTHONNOUSERSITE = "1"
$env:PIP_CACHE_DIR = "$projectRoot\.cache\pip"
$env:PIP_USER = "no"
$env:XDG_CACHE_HOME = "$projectRoot\.cache"
$env:CCACHE_DIR = "$projectRoot\.cache\ccache"
$env:CCACHE_TEMPDIR = "$projectRoot\.tmp\ccache"
$env:TMP = "$projectRoot\.tmp"
$env:TEMP = $env:TMP
$env:TMPDIR = $env:TMP
$env:GIT_OPTIONAL_LOCKS = "0"
$env:PATH = "$projectRoot\.venv\Scripts;$env:PATH"

$idfExports = & "$projectRoot\.venv\Scripts\python.exe" "$env:IDF_PATH\tools\activate.py" --export
if ($LASTEXITCODE -ne 0 -or -not $idfExports) {
    if ($LASTEXITCODE -eq 0) {
        exit 1
    }
    exit $LASTEXITCODE
}
. $idfExports

if ($NinjaJobs -gt 0) {
    if ($IdfArgs.Count -gt 0 -or -not $NinjaBuildDir) {
        throw "Direct Ninja mode requires -NinjaBuildDir and no idf.py arguments"
    }
    $resolvedBuildDir = [IO.Path]::GetFullPath($NinjaBuildDir)
    if (-not $resolvedBuildDir.StartsWith($projectRoot + "\", [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to build outside $projectRoot (actual: $resolvedBuildDir)"
    }
    & ninja -C $resolvedBuildDir -j $NinjaJobs
    exit $LASTEXITCODE
}

if ($NoCcache) {
    $IdfArgs = @("--no-ccache") + $IdfArgs
}
& "$projectRoot\.venv\Scripts\python.exe" "$env:IDF_PATH\tools\idf.py" @IdfArgs
exit $LASTEXITCODE
