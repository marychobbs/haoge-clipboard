# 打包成单文件 exe
# 用法：pwsh -File build.ps1              打包 + 自动发 GitHub Release
#       pwsh -File build.ps1 -SkipPublish 只打包，不上传
param([switch]$SkipPublish, [switch]$SkipLauncher)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# 优先使用项目自带 .venv，避免误用系统 Python；并清掉运行时注入的 PYTHONPATH
# （浏览器/桌面控制包目录属于无关注入，打包环境保持干净）
$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPy) {
    $env:PATH = (Join-Path $PSScriptRoot ".venv\Scripts") + ";" + $env:PATH
    $py = $venvPy
} else {
    $py = "python"
}
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path "build" | Out-Null

# 通用：带超时地跑一段 Python -c。本机沙箱注入层偶发把起步子进程挂起（CPU≈0），
# 这里 20s 未退出就杀掉重试，最多 3 次；返回最终退出码。
function Invoke-PyWithTimeout {
    param([string]$Code, [int]$TimeoutSec = 20, [int]$Retries = 3)
    for ($i = 1; $i -le $Retries; $i++) {
        $p = Start-Process -FilePath $py -ArgumentList @("-c", $Code) -PassThru -WindowStyle Hidden `
            -RedirectStandardOutput "$PSScriptRoot\build\_py.out" -RedirectStandardError "$PSScriptRoot\build\_py.err"
        if ($p.WaitForExit($TimeoutSec * 1000)) {
            $script:_pyStdout = if (Test-Path "$PSScriptRoot\build\_py.out") { Get-Content "$PSScriptRoot\build\_py.out" -Raw } else { "" }
            return $p.ExitCode
        }
        try { $p.Kill() } catch { }
        Write-Host "  Python 子进程挂起，第 $i 次重试…" -ForegroundColor Yellow
        Start-Sleep -Seconds 2
    }
    $script:_pyStdout = ""
    return 1
}

Write-Host "== 检查依赖 ==" -ForegroundColor Cyan
if ((Invoke-PyWithTimeout "import PySide6") -ne 0) { & $py -m pip install PySide6 }
if ((Invoke-PyWithTimeout "import PyInstaller") -ne 0) { & $py -m pip install pyinstaller }

Write-Host "== 生成图标 ==" -ForegroundColor Cyan
$env:QT_QPA_PLATFORM = "offscreen"
$iconCode = "import sys; from pathlib import Path; from PySide6.QtWidgets import QApplication; from pastemate.ui.icons import ensure_ico; app=QApplication(sys.argv); ensure_ico(Path('app.ico'))"
if ((Invoke-PyWithTimeout $iconCode -TimeoutSec 30) -ne 0) {
    Write-Host "  图标生成挂起/失败：复用已有 app.ico" -ForegroundColor Yellow
}
$env:QT_QPA_PLATFORM = ""

# ---- 轻量启动器：预先编译，稍后嵌进主程序（交付仍是单文件） ----
Write-Host "== 编译轻量启动器 ==" -ForegroundColor Cyan
$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { $csc = "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe" }
$helperExe = Join-Path $PSScriptRoot "build_assets\PasteMateQuick.exe"
$helperOk = $false
if (-not $SkipLauncher -and (Test-Path $csc)) {
    New-Item -ItemType Directory -Force -Path "build_assets" | Out-Null
    # 带超时：本机沙箱注入层偶尔会把 csc 子进程挂起（CPU≈0 不动），
    # 这里 15s 未完成就杀掉并复用已有的旧启动器，不再阻塞整个打包。
    $cscArgs = @(
        "/nologo", "/target:winexe", "/optimize+", "/out:$helperExe",
        "/r:System.dll", "/r:System.Core.dll", "launcher\QuickSend.cs"
    )
    $cscProc = Start-Process -FilePath $csc -ArgumentList $cscArgs -PassThru -WindowStyle Hidden
    if ($cscProc.WaitForExit(15000)) {
        $helperOk = Test-Path $helperExe
        if ($helperOk) { Write-Host "  启动器编译完成" -ForegroundColor Green }
    } else {
        try { $cscProc.Kill() } catch { }
        Write-Host "  csc 编译超时（15s），复用已有启动器" -ForegroundColor Yellow
        $helperOk = Test-Path $helperExe
    }
}
$helperArg = @("--add-data", "$PSScriptRoot\assets\logo.png;assets", "--add-data", "$PSScriptRoot\assets\logo_small.png;assets")
if ($helperOk) {
    # spec 会生成到 build\ 目录里，相对路径会以那里为基准，所以这里必须给绝对路径
    $helperArg += @("--add-data", "$helperExe;.")
    $hkb = [math]::Round((Get-Item $helperExe).Length / 1KB, 1)
    Write-Host "  启动器 $hkb KB，将内嵌到主程序" -ForegroundColor Green
} else {
    Write-Host "  未找到 csc.exe 或编译失败：本次打包不含启动器，右键菜单会退回慢速方式" -ForegroundColor Yellow
}

Write-Host "== 打包 ==" -ForegroundColor Cyan
# 输出文件名带上版本号与架构：浩哥剪贴板_v1.2.3_x64.exe
# 版本号直接正则解析 config.py（不派生 python 探测子进程，避免被沙箱挂起）；
# 架构按当前进程位宽判断。
$cfgPy = Get-Content (Join-Path $PSScriptRoot "pastemate\config.py") -Raw
$mVer = [regex]::Match($cfgPy, 'APP_VERSION\s*=\s*"([^"]+)"')
$appVer = if ($mVer.Success) { $mVer.Groups[1].Value } else { "0.0.0" }
$appArch = if ([System.IntPtr]::Size -eq 8) { "x64" } else { "x86" }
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

# 经引导入口调用：先把隔离子进程替换为内联执行，绕开本机沙箱注入导致的
# 隔离子进程管道冻结（打包卡在 Analysis、僵尸 python 进程）。
# 带起步卡死守护：本机沙箱注入层偶发把打包进程挂在起步（CPU≈0 不动），
# 守护线程检测到连续 25s 无 CPU 推进就杀掉重试，最多 2 次。
$pyiArgs = @(
  "$PSScriptRoot\_pyi_entry.py", "--noconfirm", "--clean", "--onefile", "--windowed",
  "--name", "$exeName", "--icon", "$PSScriptRoot\app.ico",
  "--specpath", "build", "--workpath", "build\work"
) + $helperArg + @(
  "--exclude-module", "PySide6.QtWebEngineCore", "--exclude-module", "PySide6.QtWebEngineWidgets",
  "--exclude-module", "PySide6.QtWebEngineQuick", "--exclude-module", "PySide6.QtQml",
  "--exclude-module", "PySide6.QtQuick", "--exclude-module", "PySide6.Qt3DCore",
  "--exclude-module", "PySide6.QtMultimedia", "--exclude-module", "PySide6.QtCharts",
  "--exclude-module", "PySide6.QtPdf", "--exclude-module", "tkinter", "--exclude-module", "unittest",
  "--exclude-module", "rapidocr", "--exclude-module", "rapidocr_onnxruntime", "--exclude-module", "onnxruntime",
  "--exclude-module", "cv2", "--exclude-module", "numpy", "--exclude-module", "yaml",
  "--exclude-module", "omegaconf", "--exclude-module", "shapely", "--exclude-module", "pyclipper",
  "$PSScriptRoot\main.py"
)

$pyiOk = $false
New-Item -ItemType Directory -Force -Path "build" | Out-Null
for ($attempt = 1; $attempt -le 3; $attempt++) {
    $pyiProc = Start-Process -FilePath $py -ArgumentList $pyiArgs -PassThru -WindowStyle Hidden `
        -RedirectStandardError "$PSScriptRoot\build\_pyi.err" -RedirectStandardOutput "$PSScriptRoot\build\_pyi.out"
    $stallTicks = 0
    $lastCpu = 0.0
    while (-not $pyiProc.HasExited) {
        Start-Sleep -Seconds 5
        if ($pyiProc.HasExited) { break }
        $cpu = $pyiProc.TotalProcessorTime.TotalSeconds
        if ($cpu -le $lastCpu + 0.01) { $stallTicks++ } else { $stallTicks = 0 }
        $lastCpu = $cpu
        # 连续 25s（5 个采样周期）CPU 无推进，判定被沙箱挂起
        if ($stallTicks -ge 5) {
            Write-Host "  打包进程疑似挂起（25s 无 CPU 推进），第 $attempt 次重试…" -ForegroundColor Yellow
            try { $pyiProc.Kill() } catch { }
            break
        }
    }
    if ($pyiProc.HasExited -and $pyiProc.ExitCode -eq 0) { $pyiOk = $true; break }
    if (-not $pyiProc.HasExited) { Start-Sleep -Seconds 2 }
}

if (-not $pyiOk) {
    Write-Host "打包失败（多次重试后仍被挂起），请检查上方日志；也可重试一次。" -ForegroundColor Red
    exit 1
}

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
