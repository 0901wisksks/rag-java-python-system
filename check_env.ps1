$ErrorActionPreference = "Continue"

$Root = Split-Path -Parent $PSCommandPath

$PythonServiceDir = Join-Path $Root "python-rag-service"
$JavaBackendDir = Join-Path $Root "java-backend"
$FrontendDir = Join-Path $Root "frontend"

$VenvPython = Join-Path $PythonServiceDir ".venv\Scripts\python.exe"
$RequirementsFile = Join-Path $PythonServiceDir "requirements.txt"
$PomFile = Join-Path $JavaBackendDir "pom.xml"
$EnvFile = Join-Path $PythonServiceDir ".env"

function Info($msg) {
    Write-Host "[INFO] $msg" -ForegroundColor Cyan
}

function Ok($msg) {
    Write-Host "[OK]   $msg" -ForegroundColor Green
}

function Warn($msg) {
    Write-Host "[WARN] $msg" -ForegroundColor Yellow
}

function CommandExists($name) {
    return $null -ne (Get-Command $name -ErrorAction SilentlyContinue)
}

function CheckProjectDirs {
    Info "Checking project folders..."

    if (Test-Path $PythonServiceDir) {
        Ok "python-rag-service found."
    } else {
        Warn "python-rag-service not found."
    }

    if (Test-Path $JavaBackendDir) {
        Ok "java-backend found."
    } else {
        Warn "java-backend not found."
    }

    if (Test-Path $FrontendDir) {
        Ok "frontend found."
    } else {
        Warn "frontend not found."
    }
}

function CheckPython {
    Info "Checking Python..."

    if (Test-Path $VenvPython) {
        Ok ".venv python found."
        & $VenvPython --version
        return
    }

    Warn ".venv python not found."
    Warn "If this is your first time running the project, execute:"
    Write-Host "cd $PythonServiceDir"
    Write-Host "py -3.13 -m venv .venv"
    Write-Host ".\.venv\Scripts\Activate.ps1"
    Write-Host "python -m pip install -r requirements.txt"
}

function CheckRequirementsFile {
    Info "Checking requirements.txt..."

    if (Test-Path $RequirementsFile) {
        Ok "requirements.txt found."
    } else {
        Warn "requirements.txt not found."
    }
}

function CheckPythonImports {
    Info "Checking Python packages..."

    if (-not (Test-Path $VenvPython)) {
        Warn "Skip Python package check because .venv was not found."
        return
    }

    $TempFile = Join-Path $env:TEMP "rag_import_check.py"

    $Code = @'
import importlib

modules = {
    "fastapi": "fastapi",
    "uvicorn": "uvicorn",
    "pypdf": "pypdf",
    "python-multipart": "multipart",
    "sentence-transformers": "sentence_transformers",
    "faiss-cpu": "faiss",
    "openai": "openai",
    "python-dotenv": "dotenv",
    "rapidocr": "rapidocr",
    "onnxruntime": "onnxruntime",
    "pymupdf": "fitz",
    "python-docx": "docx",
    "numpy": "numpy",
    "pillow": "PIL"
}

missing = []

for package_name, import_name in modules.items():
    try:
        importlib.import_module(import_name)
    except Exception:
        missing.append(package_name)

if missing:
    print("Missing packages:")
    for item in missing:
        print(item)
    raise SystemExit(1)

print("Python packages OK")
'@

    Set-Content -Path $TempFile -Value $Code -Encoding UTF8

    & $VenvPython $TempFile

    if ($LASTEXITCODE -eq 0) {
        Ok "Python packages look OK."
    } else {
        Warn "Some Python packages are missing."
        Warn "Run this command:"
        Write-Host "cd $PythonServiceDir"
        Write-Host ".\.venv\Scripts\Activate.ps1"
        Write-Host "python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple"
    }
}

function GetJavaVersionText {
    if (-not (CommandExists "java")) {
        return $null
    }

    try {
        $output = java -version 2>&1
        return ($output -join "`n")
    } catch {
        return $null
    }
}

function CheckJava {
    Info "Checking Java..."

    $javaText = GetJavaVersionText

    if ($null -eq $javaText) {
        Warn "Java command was not found in PATH."
        Warn "If you can run Java from IDEA, you may still start Java backend manually in IDEA."
        Warn "For command line startup, please make sure JDK 17 is installed and java is in PATH."
        return
    }

    Write-Host $javaText

    if ($javaText -match 'version "1\.(\d+)') {
        $major = [int]$matches[1]
    } elseif ($javaText -match 'version "(\d+)') {
        $major = [int]$matches[1]
    } elseif ($javaText -match 'openjdk (\d+)') {
        $major = [int]$matches[1]
    } else {
        Warn "Could not parse Java version, but java command exists."
        return
    }

    if ($major -ge 17) {
        Ok "Java version is OK."
    } else {
        Warn "Java version is lower than 17."
        Warn "Spring Boot 3.x needs JDK 17 or higher."
    }
}

function CheckPom {
    Info "Checking pom.xml..."

    if (-not (Test-Path $PomFile)) {
        Warn "pom.xml not found."
        return
    }

    $pom = Get-Content $PomFile -Raw -Encoding UTF8

    if ($pom -match '<java.version>\s*(\d+)\s*</java.version>') {
        $version = $matches[1]

        if ($version -eq "17") {
            Ok "pom.xml java.version is 17."
        } else {
            Warn "pom.xml java.version is $version."
            Warn "Recommended setting:"
            Write-Host "<java.version>17</java.version>"
        }
    } else {
        Warn "java.version was not found in pom.xml."
    }

    $mvnw = Join-Path $JavaBackendDir "mvnw.cmd"

    if (Test-Path $mvnw) {
        Ok "mvnw.cmd found."
    } else {
        Warn "mvnw.cmd not found. Java backend may need Maven installed."
    }
}

function CheckEnvFile {
    Info "Checking .env..."

    if (-not (Test-Path $EnvFile)) {
        Warn ".env not found."
        Warn "Create this file:"
        Write-Host "$EnvFile"
        Write-Host "DEEPSEEK_API_KEY=your_key_here"
        return
    }

    $envText = Get-Content $EnvFile -Raw -Encoding UTF8

    if ($envText -match 'DEEPSEEK_API_KEY\s*=\s*(.+)') {
        $value = $matches[1].Trim()

        if ($value -eq "" -or $value -eq "replace_with_your_key" -or $value -eq "your_key_here") {
            Warn "DeepSeek API key looks empty or placeholder."
        } else {
            Ok "DeepSeek API key found."
        }
    } else {
        Warn "DEEPSEEK_API_KEY not found in .env."
    }
}

function CheckPort($port, $name) {
    try {
        $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue

        if ($conn) {
            Warn "$name port $port is already in use."
        } else {
            Ok "$name port $port is free."
        }
    } catch {
        Warn "Could not check port $port."
    }
}

function CheckGitIgnore {
    Info "Checking .gitignore..."

    $GitIgnoreFile = Join-Path $Root ".gitignore"

    if (-not (Test-Path $GitIgnoreFile)) {
        Warn ".gitignore not found."
        Warn "Recommended ignored paths:"
        Write-Host "python-rag-service/.venv/"
        Write-Host "python-rag-service/.env"
        Write-Host "python-rag-service/data/uploads/"
        Write-Host "python-rag-service/data/knowledge_docs/"
        Write-Host "python-rag-service/data/documents.json"
        return
    }

    $content = Get-Content $GitIgnoreFile -Raw -Encoding UTF8

    $requiredItems = @(
        "python-rag-service/.venv/",
        "python-rag-service/.env",
        "python-rag-service/data/uploads/",
        "python-rag-service/data/knowledge_docs/",
        "python-rag-service/data/documents.json"
    )

    foreach ($item in $requiredItems) {
        if ($content -like "*$item*") {
            Ok ".gitignore contains: $item"
        } else {
            Warn ".gitignore missing: $item"
        }
    }
}
function CheckVenvSize {
    Info "Checking .venv size..."

    $VenvDir = Join-Path $PythonServiceDir ".venv"

    if (-not (Test-Path $VenvDir)) {
        Warn ".venv folder not found."
        return
    }

    $sizeBytes = (
        Get-ChildItem $VenvDir -Recurse -Force -ErrorAction SilentlyContinue |
        Measure-Object -Property Length -Sum
    ).Sum

    $sizeGB = [math]::Round($sizeBytes / 1GB, 2)

    Write-Host ".venv size: $sizeGB GB"

    if ($sizeGB -gt 2) {
        Warn ".venv is large. This is normal for AI/OCR projects, but do not upload it to GitHub."
    } else {
        Ok ".venv size looks normal."
    }
}

Write-Host ""
Write-Host "=========================================="
Write-Host "RAG Java Python System Environment Check"
Write-Host "Root: $Root"
Write-Host "=========================================="
Write-Host ""

CheckProjectDirs
CheckRequirementsFile
CheckPython
CheckPythonImports
CheckJava
CheckPom
CheckEnvFile
CheckVenvSize
CheckGitIgnore

Info "Checking ports..."
CheckPort 8000 "Python FastAPI"
CheckPort 8080 "Java Spring Boot"

Write-Host ""
Write-Host "=========================================="
Write-Host "Environment check finished."
Write-Host "Warnings are only reminders. This script will not install anything."
Write-Host "=========================================="

exit 0