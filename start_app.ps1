$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

$PythonExe = Join-Path $RootDir ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment not found at $PythonExe"
}

Write-Host "Checking Ollama models..." -ForegroundColor Cyan
ollama list

Write-Host "Starting FastAPI backend & Student UI on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $PythonExe -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" -PassThru

Write-Host "Starting Streamlit Admin Dashboard on http://127.0.0.1:8501 ..." -ForegroundColor Green
$AdminProc = Start-Process -FilePath $PythonExe -ArgumentList "-m", "streamlit", "run", "backend\admin_dashboard.py", "--server.port", "8501" -PassThru

Write-Host ""
Write-Host "CampusConnect AI is running!" -ForegroundColor Yellow
Write-Host "  Student Helpdesk UI : http://127.0.0.1:8000"
Write-Host "  API Docs (Swagger)  : http://127.0.0.1:8000/docs"
Write-Host "  Admin Dashboard     : http://127.0.0.1:8501"
Write-Host "Press Ctrl+C in this window or close the spawned windows to stop."

try {
    Wait-Process -Id $BackendProc.Id, $AdminProc.Id
} finally {
    if (-not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force }
    if (-not $AdminProc.HasExited) { Stop-Process -Id $AdminProc.Id -Force }
}
