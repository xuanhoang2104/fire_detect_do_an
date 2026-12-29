# Chuoi PHU sau chain_obj.ps1 (17/10/2026). ASCII only. Cho "HET CHUOI DO VAT" -> WiSE-FT cho B -> chon theo val_B -> cham bo do.
# Ung vien: theta0 (YOLOE goc, dau lop dong), B, B tron WiSE alpha .25/.5/.75. QUY TAC (chot truoc): mAP50 cao nhat tren val_B
# (khung video 02/12-13, 03/07-08 do thay gan nhan); bo do (24 khung) chi de BAO CAO. Ket thuc "HET CHUOI PHU".
$S = "E:\firesmoke_obj\scripts"
$O = "E:\firesmoke_obj"
$log = "$O\chain.log"
function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm:ss') $m" | Out-File -Append -Encoding ascii $log }
function Run($cmd, $out) { cmd /c "$cmd > `"$out`" 2>&1"; return $LASTEXITCODE }
$env:PYTORCH_CUDA_ALLOC_CONF = "expandable_segments:True"
$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:PYTHONIOENCODING = "utf-8"
while (-not (Select-String -Path $log -Pattern "HET CHUOI DO VAT" -Quiet)) { Start-Sleep 120 }
Log "BAT DAU CHUOI PHU (WiSE B)"
$T0 = "$O\runs\wise\theta0.pt"
$B = "$O\runs\B_26l\weights\best.pt"
Run "python -P $S\val_on.py $T0 E:/firesmoke_obj/data/data_B.yaml $O\valB_theta0.json" "$O\valB_theta0.log" | Out-Null
foreach ($a in @("0.25", "0.5", "0.75")) {
  Run "python -P $S\wise.py $T0 $B $a $O\runs\wise\B_w$a.pt" "$O\wise_B_$a.log" | Out-Null
  Run "python -P $S\val_on.py $O\runs\wise\B_w$a.pt E:/firesmoke_obj/data/data_B.yaml $O\valB_B_w$a.json" "$O\valB_B_w$a.log" | Out-Null
  Run "python -P $S\predict_systems.py ft:$O\runs\wise\B_w$a.pt --name B_w$a" "$O\pred_B_w$a.log" | Out-Null
  Run "python -P $S\predict_systems.py ft:$O\runs\wise\B_w$a.pt --clip --name B_w${a}_clip" "$O\pred_B_w${a}c.log" | Out-Null
}
Run "python -P $S\eval_objects.py yoloe640_clip smoke A_26l B_26l B_26l_clip B_26l_sahi B_26l_sahi_clip B_w0.25 B_w0.5 B_w0.75 B_w0.25_clip B_w0.5_clip B_w0.75_clip" "$O\eval_final.txt" | Out-Null
Log "HET CHUOI PHU"
