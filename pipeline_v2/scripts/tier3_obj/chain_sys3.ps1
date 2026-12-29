# Kiem chung TOAN HE (19/10/2026): 31_run_hybrid.py --context tren video nhom con tren Drive (01 + 03), Tier 3 cu vs che do gop
# (configs/tier3_context_gop.yaml). Moi cau hinh 2 worker. Log chain.log, ket thuc "HET KIEM CHUNG TOAN HE 3".
$P = "G:\.shortcut-targets-by-id\1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ\uploads\Cuong\pipeline_v2"
$R = "G:\.shortcut-targets-by-id\1g9Z3Z6sTe_8UdhTX9V3-bh_N7kUhvkfd\FIRE & SMOKE"
$O = "E:\firesmoke_obj"
$log = "$O\chain.log"
function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm:ss') $m" | Out-File -Append -Encoding ascii $log }
$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:PYTHONIOENCODING = "utf-8"
Set-Location $P
Log "BAT DAU KIEM CHUNG TOAN HE 3 (gop + an toan + khong lam yeu)"
foreach ($c in @(,@("gop3", "--ctx-cfg configs/tier3_context_gop.yaml"))) {
  $name = $c[0]; $extra = $c[1]
  $procs = @()
  foreach ($w in 0..1) {
    $procs += Start-Process -PassThru -WindowStyle Hidden cmd.exe -ArgumentList "/c python scripts\tier2\31_run_hybrid.py --root `"$R`" --out $O\sys_$name --context $extra --worker $w --n-workers 2 > $O\sys_${name}_w$w.log 2>&1"
  }
  $procs | Wait-Process
  Log "toan he $name xong"
}
Log "HET KIEM CHUNG TOAN HE 3"
