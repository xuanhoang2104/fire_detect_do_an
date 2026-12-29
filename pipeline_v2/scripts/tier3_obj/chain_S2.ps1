# Vong 2 MO PHONG (19/10/2026). ASCII only. Cho synth/models_v2.json -> render 12 goc (renders2) -> ghep 6000 anh (syn2, nen +
# vat 3D + anh cat SAM ban tho/lu huong/nhang) -> train S2 (cong thuc B, bo train_S + syn2) -> WiSE -> du doan dev + bo do ->
# round_eval r2 (chon theo dev). Log chain.log, ket thuc "HET VONG 2".
$S = "E:\firesmoke_obj\scripts"
$O = "E:\firesmoke_obj"
$log = "$O\chain.log"
function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm:ss') $m" | Out-File -Append -Encoding ascii $log }
function Run($cmd, $out) { cmd /c "$cmd > `"$out`" 2>&1"; return $LASTEXITCODE }
$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:PYTHONIOENCODING = "utf-8"
while (-not (Test-Path "$O\synth\models_v2.json")) { Start-Sleep 60 }
Log "BAT DAU VONG 2"
Run "python -P $S\prep_models.py $O\synth\models_v2.json $O\synth\models_v2_all.json" "$O\synth\prep_v2.log" | Out-Null
cmd /c "E:\tools\blender-4.2.3-windows-x64\blender.exe -b --factory-startup -P $S\render_views.py -- $O\synth\models_v2_all.json $O\synth\renders2 12 320 2>&1 | findstr /C:`"RENDER`" > $O\synth\render2.log"
Log "render vong 2 xong"
$rc = Run "python -P $S\synth_compose.py 6000 syn2 train_S2 train_S" "$O\synth_compose2.log"; Log "ghep vong 2 rc=$rc"
$rc = Run "python -P $S\train_obj.py --data E:/firesmoke_obj/data/data_S2.yaml --name S2_26l" "$O\train_S2.log"; Log "train S2 rc=$rc"
$T0 = "$O\runs\wise\theta0.pt"
$W = "$O\runs\S2_26l\weights\best.pt"
foreach ($a in @("0.25", "0.5", "0.75")) { Run "python -P $S\wise.py $T0 $W $a $O\runs\wise\S2_w$a.pt" "$O\wise_S2_$a.log" | Out-Null }
foreach ($n in @("S2", "S2_w0.25", "S2_w0.5", "S2_w0.75")) {
  $w = if ($n -eq "S2") { $W } else { "$O\runs\wise\$n.pt" }
  Run "python -P $S\predict_systems.py ft:$w --clip --name ${n}_clip" "$O\pred_${n}_c.log" | Out-Null
  Run "python -P $S\predict_systems.py ft:$w --clip --name dev_${n}_clip --test E:/firesmoke_obj/devset" "$O\pred_dev_${n}_c.log" | Out-Null
}
$rc = Run "python -P $S\round_eval.py r2 $O\round2.json" "$O\round_r2.txt"; Log "cham vong 2 rc=$rc (round_r2.txt)"
Log "HET VONG 2"
