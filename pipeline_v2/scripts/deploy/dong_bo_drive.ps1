<#
Dong bo len Google Drive (thu muc Cuong/ tren G:) nhung thu muc chi nam tren may nay (E:). 28/11/2026.
Chay lai bat cu luc nao: robocopy /MIR chi chep phan thay doi va xoa ben Drive phan da xoa ben E:.

  powershell -ExecutionPolicy Bypass -File scripts/deploy/dong_bo_drive.ps1                 # ca 3 phan
  powershell -ExecutionPolicy Bypass -File scripts/deploy/dong_bo_drive.ps1 -Chi goi,app    # chon phan
  powershell -ExecutionPolicy Bypass -File scripts/deploy/dong_bo_drive.ps1 -Thu            # chi liet ke, khong chep

Phan:
  goi        E:\firesmoke_deploy_GScV8b_2012 -> Cuong\firesmoke_deploy (goi giao may chu = ban app dang dung, du trong so; 1.2 + N8 tu 20/12, truoc: _2711b)
  app        E:\fire_detect_do_an             -> Cuong\ban_su_dung\app_fire_detect_do_an (bo .git, node_modules, .venv,
             ket qua chay app, *.local.yaml / .env vi co mat khau camera / token)
  thi_nghiem E:\firesmoke_obj, E:\firesmoke_tmp, E:\claude_agents, log o goc E: -> Cuong\thi_nghiem\...
             chi CODE + giao thuc + ket qua (json/csv/log/md) + trong so best.pt. Du lieu do du an tu tao (video DEV/holdout,
             nhan kappa, anh tong hop...) chep 1 lan bang luu_tru_E.py -> Cuong\du_lieu_tao_ra; phan con lai chi o E:
             (Cuong\thi_nghiem\CHUA_TAI_LEN.md). 29/11: app chuyen vao Cuong\ban_su_dung; goi GScV8b thay goi giao may chu.
Log: E:\firesmoke_tmp\dong_bo_drive_<ngay>.log. Gioi han: 1 tien trinh robocopy (quy tac <= 3 tien trinh doc G:).
#>
param([string[]]$Chi = @('goi', 'app', 'thi_nghiem'), [switch]$Thu)
$ErrorActionPreference = 'Stop'
$Cuong = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path     # ...\uploads\Cuong
if ((Split-Path $Cuong -Leaf) -ne 'Cuong') { throw "Khong tim thay thu muc Cuong tu $PSScriptRoot" }
$Log = "E:\firesmoke_tmp\dong_bo_drive_$(Get-Date -Format yyyyMMdd).log"
$Media = @('*.mp4', '*.avi', '*.mkv', '*.mov', '*.jpg', '*.jpeg', '*.png', '*.bmp', '*.webp', '*.gif', '*.glb',
           '*.pt', '*.pth', '*.ts', '*.onnx', '*.engine', '*.safetensors', '*.npy', '*.npz', '*.zip', '*.tar', '*.cache',
           '*.metadata', '*.pyc', 'desktop.ini')
$Chung = @('/R:2', '/W:5', '/XJ', '/NP', '/NDL', '/FFT', "/UNILOG+:$Log", '/TEE')
if ($Thu) { $Chung += '/L' }
$Loi = 0

function Copy-Mirror([string]$Src, [string]$Dst, [string[]]$Xd = @(), [string[]]$Xf = @(), [string[]]$Them = @('/MIR')) {
    if (-not (Test-Path $Src)) { Write-Warning "Bo qua (khong co): $Src"; return }
    $a = @($Src, $Dst) + $Them + $Chung
    if ($Xd) { $a += '/XD'; $a += $Xd }
    if ($Xf) { $a += '/XF'; $a += $Xf }
    "`n=== $Src -> $Dst" | Tee-Object -FilePath $Log -Append | Out-Host
    & robocopy @a | Select-String -Pattern 'Dirs :|Files :|Bytes :|ERROR' | Out-Host
    if ($LASTEXITCODE -ge 8) { $script:Loi++; Write-Warning "robocopy loi ($LASTEXITCODE): $Src" }
}

if ('goi' -in $Chi) {
    Copy-Mirror 'E:\firesmoke_deploy_GScV8b_2012' "$Cuong\firesmoke_deploy" `
        -Xd @('__pycache__', '.pytest_cache', 'E:\firesmoke_deploy_GScV8b_2012\data\jobs') -Xf @('desktop.ini', '*.pyc')
}
if ('app' -in $Chi) {
    Copy-Mirror 'E:\fire_detect_do_an' "$Cuong\ban_su_dung\app_fire_detect_do_an" `
        -Xd @('.git', 'node_modules', '.venv', '.venv_firesmoke_v2', '__pycache__', '.pytest_cache',
              'E:\fire_detect_do_an\FIRE_SMOKE_DETECT\runs\detect\app', 'E:\fire_detect_do_an\FIRE_SMOKE_DETECT\Claude outputs') `
        -Xf @('*.local.yaml', '.env', 'desktop.ini', '*.pyc', 'firewatch.db*')
}
if ('thi_nghiem' -in $Chi) {
    $T = "$Cuong\thi_nghiem"
    $XdObj = @('public', 'labels', 'images', '__pycache__', '.pytest_cache', 'E:\firesmoke_obj\enroll',
               'E:\firesmoke_obj\ngoai_nha\dl')   # 29/12: tai ve Charades/Breakfast (giay phep cam phan phoi lai)
    # 04/12/2026: firesmoke_obj / firesmoke_tmp da CHUYEN HAN len Drive (chuyen_E_len_drive.py) va bi xoa khoi E: -> chi chep
    # them (/E), KHONG /MIR: neu E: chi con mot phan, /MIR se xoa tren Drive nhung file da chuyen.
    Copy-Mirror 'E:\firesmoke_obj' "$T\firesmoke_obj" -Xd $XdObj -Xf $Media -Them @('/E')
    # trong so da train (best.pt) - chep them; /MIR o tren khong xoa file bi /XF loai (da thu 28/11)
    Copy-Mirror 'E:\firesmoke_obj' "$T\firesmoke_obj" -Xd $XdObj -Them @('best.pt', '/S')
    # firesmoke_tmp: bo sinh bao cao / slide can ca anh dau vao -> giu anh, bo video / trong so / goi nen
    Copy-Mirror 'E:\firesmoke_tmp' "$T\firesmoke_tmp" -Them @('/E') -Xd @('__pycache__', '.pytest_cache', 'clip_cache') `
        -Xf @('*.mp4', '*.avi', '*.mkv', '*.mov', '*.pt', '*.pth', '*.ts', '*.onnx', '*.engine', '*.safetensors', '*.npy',
              '*.npz', '*.zip', '*.tar', '*.cache', '*.pyc', 'desktop.ini', '*.local.yaml', '.env')
    Copy-Mirror 'E:\claude_agents' "$T\claude_agents" -Xd @('__pycache__', 'out') -Xf @('*.pyc', 'usage.jsonl', 'desktop.ini')
    Copy-Mirror 'E:\' "$T\logs_E" -Them @('firesmoke_*.log', 'firesmoke_*.err', 'firesmoke_*.lan1', 'trial_*.log', 'gpu_trial.txt',
                                         'firewatch_*.log', '/LEV:1')
}
if ($Loi) { throw "$Loi lan robocopy loi - xem $Log" }
"Xong ($(Get-Date -Format 'HH:mm')). Log: $Log" | Tee-Object -FilePath $Log -Append
