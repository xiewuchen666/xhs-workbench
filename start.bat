@echo off
setlocal
set "ROOT=%~dp0"
set "MCP_BIN=%ROOT%xiaohongshu-mcp-src\xiaohongshu-mcp.exe"
set "MCP_DATA=%ROOT%mcp-data"
set "WB_DIR=%ROOT%xhs-workbench"
set "COOKIES_PATH=%MCP_DATA%\cookies.json"
set "XHS_MCP_LOG_FILE=%MCP_DATA%\mcp.log"
set "XHS_MCP_BASE=http://127.0.0.1:18060"
set "MCP_STARTED=0"

if not exist "%MCP_DATA%" mkdir "%MCP_DATA%"

powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:18060/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if errorlevel 1 (
    echo [1/2] Starting xiaohongshu-mcp on 127.0.0.1:18060 ...
    pushd "%MCP_DATA%"
    start "xhs-caiji-mcp" /min "%MCP_BIN%" -port 127.0.0.1:18060 -log-file "%XHS_MCP_LOG_FILE%"
    popd
    set "MCP_STARTED=1"

    powershell -NoProfile -Command "for ($i=0; $i -lt 30; $i++) { try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:18060/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] xiaohongshu-mcp failed to start on 127.0.0.1:18060.
        pause
        exit /b 1
    )
    echo       xiaohongshu-mcp is ready.
) else (
    echo [1/2] xiaohongshu-mcp is already running on 127.0.0.1:18060.
)

echo [2/2] Starting xhs-workbench on http://127.0.0.1:18080 ...
start "" http://127.0.0.1:18080

cd /d "%WB_DIR%"
"%WB_DIR%\.venv\Scripts\python.exe" "%WB_DIR%\app.py"

if "%MCP_STARTED%"=="1" (
    taskkill /FI "WINDOWTITLE eq xhs-caiji-mcp*" /T /F >nul 2>&1
)
pause
