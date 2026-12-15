# 打包成单文件 exe
# 用法：powershell -ExecutionPolicy Bypass -File build.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "== 检查依赖 ==" -ForegroundColor Cyan
python -c "import PySide6" 2>$null
if ($LASTEXITCODE -ne 0) { python -m pip install PySide6 }
python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) { python -m pip install pyinstaller }

Write-Host "== 生成图标 ==" -ForegroundColor Cyan
$env:QT_QPA_PLATFORM = "offscreen"
python -c "import sys; from pathlib import Path; from PySide6.QtWidgets import QApplication; from pastemate.ui.icons import ensure_ico; app=QApplication(sys.argv); ensure_ico(Path('app.ico'))"
$env:QT_QPA_PLATFORM = ""

# ---- 轻量启动器：预先编译，稍后嵌进主程序（交付仍是单文件） ----
Write-Host "== 编译轻量启动器 ==" -ForegroundColor Cyan
$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { $csc = "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe" }
$helperOk = $false
if (Test-Path $csc) {
    New-Item -ItemType Directory -Force -Path "build_assets" | Out-Null
    & $csc /nologo /target:winexe /optimize+ /out:"build_assets\PasteMateQuick.exe" `
        /r:System.dll /r:System.Core.dll "launcher\QuickSend.cs" | Out-Null
    $helperOk = Test-Path "build_assets\PasteMateQuick.exe"
}
$helperArg = @()
if ($helperOk) {
    $helperArg = @("--add-data", "build_assets\PasteMateQuick.exe;.")
    $hkb = [math]::Round((Get-Item "build_assets\PasteMateQuick.exe").Length / 1KB, 1)
    Write-Host "  启动器 $hkb KB，将内嵌到主程序" -ForegroundColor Green
} else {
    Write-Host "  未找到 csc.exe 或编译失败：本次打包不含启动器，右键菜单会退回慢速方式" -ForegroundColor Yellow
}

Write-Host "== 打包 ==" -ForegroundColor Cyan
# 输出文件名带上版本号与架构：浩哥剪贴板_v1.2.3_x64.exe
$appVer = (python -c "from pastemate.config import APP_VERSION; print(APP_VERSION)" 2>$null | Select-Object -Last 1)
$appVer = "$appVer".Trim()
if (-not $appVer) { $appVer = "0.0.0" }
$appArch = (python -c "import struct; print('x64' if struct.calcsize('P')==8 else 'x86')" 2>$null | Select-Object -Last 1)
$appArch = "$appArch".Trim()
if (-not $appArch) { $appArch = "x64" }
$exeName = "浩哥剪贴板_v${appVer}_${appArch}"
Write-Host "  文件名：$exeName.exe" -ForegroundColor Green

# 不覆盖已有产物：同名 exe 已存在时，先把旧文件改名留档再打包
$outExe = "dist\$exeName.exe"
if (Test-Path $outExe) {
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $keepName = "${exeName}_旧_$stamp.exe"
    Rename-Item -LiteralPath $outExe -NewName $keepName -Force
    Write-Host "  同名产物已存在，旧文件留档为 $keepName" -ForegroundColor DarkGray
}

python -m PyInstaller --noconfirm --clean --onefile --windowed --name "$exeName" --icon app.ico `
  --specpath build --workpath build\work `
  $helperArg `
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.QtWebEngineQuick --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick `
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts `
  --exclude-module PySide6.QtPdf --exclude-module tkinter --exclude-module unittest `
  --exclude-module rapidocr --exclude-module rapidocr_onnxruntime --exclude-module onnxruntime `
  --exclude-module cv2 --exclude-module numpy --exclude-module yaml --exclude-module omegaconf `
  --exclude-module shapely --exclude-module pyclipper `
  main.py

if (Test-Path $outExe) {
    $mb = [math]::Round((Get-Item $outExe).Length / 1MB, 1)
    Write-Host "== 完成：dist\$exeName.exe ($mb MB) ==" -ForegroundColor Green
    # 刻意不清理 dist 里的其它 exe：每个历史版本都留着，方便随时回滚
    $others = Get-ChildItem "dist\*.exe" -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne "$exeName.exe" }
    if ($others) {
        Write-Host "  dist 里保留的历史版本：$($others.Count) 个" -ForegroundColor DarkGray
        $others | ForEach-Object { Write-Host "    $($_.Name)" -ForegroundColor DarkGray }
    }
    # 清掉 PyInstaller 的中间产物（四五百 MB），下次打包会自动重建
    Remove-Item -Recurse -Force build -ErrorAction SilentlyContinue
    Write-Host "  已清理打包中间目录 build\" -ForegroundColor DarkGray
} else {
    Write-Host "打包失败，请检查上方日志" -ForegroundColor Red
    exit 1
}
