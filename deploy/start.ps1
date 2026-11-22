param([int]$Port = 8000)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$App = Join-Path $ProjectRoot "backend\app.py"
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $App --port $Port
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python $App --port $Port
} else {
    throw "未找到 Python 3。请先安装 Python 3，或直接使用解释器运行 backend/app.py。"
}
