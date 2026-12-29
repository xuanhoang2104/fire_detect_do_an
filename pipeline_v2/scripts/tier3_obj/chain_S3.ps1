# Vong 4 (19/10/2026). ASCII only. Ghep syn3 (vat DAT LEN mat do/san + bong, phoi canh) -> train S3 (cong thuc B, train_S da xoa
# nhan logo + syn3) -> cham che do gop (S3 thay S2, 2 luat an toan) qua context.py tren dev + bo do -> toan he 30 video (sys_gop4).
$S = "E:\firesmoke_obj\scripts"
$O = "E:\firesmoke_obj"
$P = "G:\.shortcut-targets-by-id\1SZUQ1V8Xi460VLLE3izF3QmNnTOHE2QJ\uploads\Cuong\pipeline_v2"
$R = "G:\.shortcut-targets-by-id\1g9Z3Z6sTe_8UdhTX9V3-bh_N7kUhvkfd\FIRE & SMOKE"
$log = "$O\chain.log"
function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm:ss') $m" | Out-File -Append -Encoding ascii $log }
function Run($cmd, $out) { cmd /c "$cmd > `"$out`" 2>&1"; return $LASTEXITCODE }
$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:PYTHONIOENCODING = "utf-8"
Log "BAT DAU VONG 4"
$rc = Run "python -P $S\synth_compose.py 6000 syn3 train_S3 train_S" "$O\synth_compose3.log"; Log "ghep syn3 rc=$rc"
$rc = Run "python -P $S\train_obj.py --data E:/firesmoke_obj/data/data_S3.yaml --name S3_26l" "$O\train_S3.log"; Log "train S3 rc=$rc"
Copy-Item "$O\runs\S3_26l\weights\best.pt" "$P\weights\candidates\tier3_S3.pt"
$rc = Run "python -P $S\eval_ctx.py $P\configs\tier3_context_gop_S3.yaml gop_S3" "$O\eval_ctx_gop_S3.log"; Log "cham gop S3 rc=$rc"
Set-Location $P
$procs = @()
foreach ($w in 0..1) {
  $procs += Start-Process -PassThru -WindowStyle Hidden cmd.exe -ArgumentList "/c python scripts\tier2\31_run_hybrid.py --root `"$R`" --out $O\sys_gop4 --context --ctx-cfg configs/tier3_context_gop_S3.yaml --worker $w --n-workers 2 > $O\sys_gop4_w$w.log 2>&1"
}
$procs | Wait-Process
Log "toan he gop4 xong"
Log "HET VONG 4"
