# 打包成单文件 exe
# 用法：pwsh -File build.ps1              打包 + 自动发 GitHub Release
#       pwsh -File build.ps1 -SkipPublish 只打包，不上传
param([switch]$SkipPublish)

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
$helperArg = @("--add-data", "$PSScriptRoot\assets\logo.png;assets", "--add-data", "$PSScriptRoot\assets\logo_small.png;assets")
if ($helperOk) {
    # spec 会生成到 build\ 目录里，相对路径会以那里为基准，所以这里必须给绝对路径
    $helperArg += @("--add-data", "$PSScriptRoot\build_assets\PasteMateQuick.exe;.")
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

python -m PyInstaller --noconfirm --clean --onefile --windowed --name "$exeName" --icon "$PSScriptRoot\app.ico" `
  --specpath build --workpath build\work `
  $helperArg `
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.QtWebEngineQuick --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick `
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtMultimedia --exclude-module PySide6.QtCharts `
  --exclude-module PySide6.QtPdf --exclude-module tkinter --exclude-module unittest `
  --exclude-module rapidocr --exclude-module rapidocr_onnxruntime --exclude-module onnxruntime `
  --exclude-module cv2 --exclude-module numpy --exclude-module yaml --exclude-module omegaconf `
  --exclude-module shapely --exclude-module pyclipper `
  "$PSScriptRoot\main.py"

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

# ---- 发布：提交代码 + 推送到 GitHub + 把 exe 挂到 Release ----
# 任何一步失败都只警告，不影响已经打好的 exe
if ($SkipPublish) {
    Write-Host "  已指定 -SkipPublish，跳过发布" -ForegroundColor DarkGray
    exit 0
}

Write-Host "== 发布到 GitHub ==" -ForegroundColor Cyan

# 找 gh：先看 PATH，再看固定安装位置
$gh = $null
$cmd = Get-Command gh -ErrorAction SilentlyContinue
if ($cmd) { $gh = $cmd.Source }
if (-not $gh) {
    $cand = "C:\Users\$env:USERNAME\Doubao\tools\gh\bin\gh.exe"
    if (Test-Path $cand) { $gh = $cand }
}
if (-not $gh) {
    Write-Host "  没找到 gh 命令行，跳过发布。exe 已打好，可手动发：
    gh release create v$appVer `"dist\$exeName.exe`"" -ForegroundColor Yellow
    exit 0
}

$env:GIT_TERMINAL_PROMPT = "0"

# 1) 提交并推送源码
$dirty = git status --porcelain
if ($dirty) {
    Write-Host "  提交源码变更…" -ForegroundColor DarkGray
    git add -A | Out-Null
    git commit -q -m "v$appVer 打包发布" --no-verify | Out-Null
}
# 用 gh 的令牌直接推，绕开 Windows 凭据管理器的交互（在后台跑会卡住）
$tok = ((& $gh auth token 2>$null) | Out-String).Trim()
$nwo = ((& $gh repo view --json nameWithOwner --jq .nameWithOwner 2>$null) | Out-String).Trim()
$pushOk = $false
for ($i = 1; $i -le 3; $i++) {
    if ($tok -and $nwo) {
        git -c credential.helper= push "https://x-access-token:$tok@github.com/$nwo.git" main 2>&1 | Out-Null
    } else {
        git push origin main 2>&1 | Out-Null
    }
    if ($LASTEXITCODE -eq 0) { $pushOk = $true; break }
    if ($i -lt 3) { Start-Sleep -Seconds 4 }
}
if ($pushOk) {
    Write-Host "  源码已推送到 origin/main" -ForegroundColor Green
} else {
    Write-Host "  源码推送失败（网络原因），Release 继续尝试" -ForegroundColor Yellow
}

# 2) 上传 exe 到 Release（附件用纯英文名，避免中文被 GitHub 吞掉）
$tag = "v$appVer"
$assetName = "haoge-clipboard_${tag}_${appArch}.exe"
$tmpAsset = Join-Path $env:TEMP $assetName
Copy-Item -LiteralPath $outExe -Destination $tmpAsset -Force

$hasRelease = $false
& $gh release view $tag --json tagName 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) { $hasRelease = $true }

$notes = "Windows $appArch 单文件，绿色免安装，双击即用。"
$relOk = $false
for ($i = 1; $i -le 3; $i++) {
    if ($hasRelease) {
        & $gh release upload $tag $tmpAsset --clobber 2>&1 | Out-Null
    } else {
        & $gh release create $tag --title "v$appVer" --notes $notes $tmpAsset 2>&1 | Out-Null
    }
    if ($LASTEXITCODE -eq 0) { $relOk = $true; break }
    $hasRelease = $true   # 第二次起改用 upload --clobber，避免重复建 tag
    if ($i -lt 3) { Start-Sleep -Seconds 4 }
}
Remove-Item $tmpAsset -Force -ErrorAction SilentlyContinue

if ($relOk) {
    # 最新一版标为 Latest
    & $gh release edit $tag --latest 2>&1 | Out-Null
    Write-Host "  Release 已更新：https://github.com/marychobbs/haoge-clipboard/releases/tag/$tag" -ForegroundColor Green
} else {
    Write-Host "  Release 上传失败（网络原因）。稍后可手动重试：" -ForegroundColor Yellow
    Write-Host "    gh release upload $tag `"dist\$exeName.exe`" --clobber" -ForegroundColor DarkGray
    exit 0
}
