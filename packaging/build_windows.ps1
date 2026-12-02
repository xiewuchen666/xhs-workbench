param(
    [string]$Version = "1.0.0",
    [string]$PythonExe = ""
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$McpSrcDir = Join-Path $RootDir "xiaohongshu-mcp-src"
$McpOutExe = Join-Path $McpSrcDir "xiaohongshu-mcp.exe"
$DistAppDir = Join-Path $RootDir "dist\XhsWorkbench"
$ArtifactDir = Join-Path $RootDir "release-artifacts"

if (-not $PythonExe) {
    $VenvPy = Join-Path $RootDir "xhs-workbench\.venv\Scripts\python.exe"
    if (Test-Path $VenvPy) {
        $PythonExe = $VenvPy
    } else {
        $PythonExe = "python"
    }
}

Write-Host "=== [1/5] 编译 xiaohongshu-mcp.exe (windows/amd64, v$Version) ==="
Push-Location $McpSrcDir
try {
    $env:GOOS = "windows"
    $env:GOARCH = "amd64"
    $env:CGO_ENABLED = "0"
    go build -trimpath -ldflags "-s -w -X main.version=v$Version" -o $McpOutExe .
} finally {
    Pop-Location
}

Write-Host "=== [2/5] 生成跨平台应用图标 ==="
& $PythonExe (Join-Path $RootDir "packaging\generate_icons.py")

Write-Host "=== [3/5] 使用 PyInstaller 封装独立桌面窗口程序 ==="
$BuildMetaPath = Join-Path $RootDir "desktop\_build_meta.py"
Set-Content -Path $BuildMetaPath -Value "APP_VERSION = `"$Version`"" -Encoding UTF8
$env:XHS_APP_VERSION = $Version
$env:XHS_MCP_BINARY = $McpOutExe
Push-Location $RootDir
try {
    if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
    if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }
    & $PythonExe -m PyInstaller --clean --noconfirm (Join-Path $RootDir "packaging\xhs_workbench.spec")
} finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path $ArtifactDir | Out-Null

Write-Host "=== [4/5] 打包绿色便携压缩包 (ZIP) ==="
$PortableStage = Join-Path $RootDir "build\portable-stage"
if (Test-Path $PortableStage) { Remove-Item -Recurse -Force $PortableStage }
$PortableAppDir = Join-Path $PortableStage "XhsWorkbench-v$Version-windows-x64"
Copy-Item -Recurse -Force $DistAppDir $PortableAppDir
Set-Content -Path (Join-Path $PortableAppDir "portable.flag") -Value "portable-mode" -Encoding UTF8

$ZipPath = Join-Path $ArtifactDir "XhsWorkbench-v$Version-windows-x64-portable.zip"
if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
Compress-Archive -Path $PortableAppDir -DestinationPath $ZipPath -CompressionLevel Optimal
Write-Host "已生成便携包: $ZipPath"

Write-Host "=== [5/5] 编译 Windows 安装程序 (Inno Setup) ==="
$IsccCandidates = @(
    (Get-Command iscc -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
) | Where-Object { $_ -and (Test-Path $_) }

if ($IsccCandidates.Count -gt 0) {
    $Iscc = $IsccCandidates[0]
    & $Iscc "/DMyAppVersion=$Version" (Join-Path $RootDir "packaging\windows\installer.iss")
    Write-Host "已生成安装程序: $(Join-Path $ArtifactDir "XhsWorkbench-v$Version-windows-x64-setup.exe")"
} else {
    Write-Warning "未检测到 Inno Setup 6 (ISCC.exe)，跳过 .exe 安装包生成；GitHub Actions 中将自动构建安装包。"
}
