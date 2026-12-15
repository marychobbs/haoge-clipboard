# 打包成单文件 exe
# 用法：powershell -ExecutionPolicy Bypass -File build.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "== 检查依赖 ==" -ForegroundColor Cyan
python -c "import PySide6" 2>$null
if ($LASTEXITCODE -ne 0) { python -m pip install PySide6 }
python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) { python -m pip install pyinstaller }
# 离线 OCR：引擎与模型一起打进 exe，交付后开箱可用、不需要联网
python -c "import rapidocr, onnxruntime, numpy" 2>$null
if ($LASTEXITCODE -ne 0) { python -m pip install rapidocr onnxruntime }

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

# cv2 自带一个 39MB 的 ffmpeg 视频编解码 dll，OCR 完全用不到：
# 打包期间临时挪开，打完再放回去，能省十几 MB 体积
$cv2dir = (python -c "import cv2,os;print(os.path.dirname(cv2.__file__))" 2>$null | Select-Object -Last 1)
$cv2dir = "$cv2dir".Trim()
$ffmpegDll = $null
if ($cv2dir -and (Test-Path $cv2dir)) {
    $ffmpegDll = Get-ChildItem $cv2dir -Filter "opencv_videoio_ffmpeg*.dll" -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($ffmpegDll) {
        Rename-Item -LiteralPath $ffmpegDll.FullName -NewName "$($ffmpegDll.Name).bak" -Force
        Write-Host "  临时移出 $($ffmpegDll.Name)（打包结束自动放回）" -ForegroundColor DarkGray
    }
}

try {
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "$exeName" --icon app.ico `
  $helperArg `
  --collect-data rapidocr --collect-submodules rapidocr `
  --collect-binaries onnxruntime --collect-submodules onnxruntime `
  --hidden-import onnxruntime --hidden-import numpy --hidden-import cv2 `
  --hidden-import yaml --hidden-import omegaconf --hidden-import shapely --hidden-import pyclipper `
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.QtWebEngineQuick --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick `
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts `
  --exclude-module PySide6.QtPdf --exclude-module tkinter --exclude-module unittest `
  --exclude-module matplotlib --exclude-module pandas --exclude-module scipy --exclude-module torch `
  main.py

if (Test-Path "dist\$exeName.exe") {
    $mb = [math]::Round((Get-Item "dist\$exeName.exe").Length / 1MB, 1)
    Write-Host "== 完成：dist\$exeName.exe ($mb MB) ==" -ForegroundColor Green
    # 清掉旧版本留下的同名系列文件与独立启动器，dist 里只保留本次产物
    Get-ChildItem "dist\*.exe" -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -ne "$exeName.exe" } |
        ForEach-Object { Remove-Item $_.FullName -Force; Write-Host "  清理旧文件：$($_.Name)" -ForegroundColor DarkGray }
} else {
    Write-Host "打包失败，请检查上方日志" -ForegroundColor Red
    exit 1
}
}
finally {
    if ($ffmpegDll) {
        $bak = "$($ffmpegDll.FullName).bak"
        if (Test-Path -LiteralPath $bak) {
            Rename-Item -LiteralPath $bak -NewName $ffmpegDll.Name -Force
            Write-Host "  已放回 $($ffmpegDll.Name)" -ForegroundColor DarkGray
        }
    }
}
