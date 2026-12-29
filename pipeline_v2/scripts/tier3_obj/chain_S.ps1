# Chuoi MO PHONG (18-19/10/2026). ASCII only. Cho render xong -> ghep 3000 anh -> train S (= cong thuc B: dong bang backbone,
# LR 1e-4, 20 ep, bo train_B + anh mo phong) -> WiSE .25/.5/.75 -> chon tren 4 khung dev Ezviz (select_model.py, cung quy tac B)
# -> cham bo do. Log chain.log, ket thuc "HET CHUOI MO PHONG".
$S = "E:\firesmoke_obj\scripts"
$O = "E:\firesmoke_obj"
$log = "$O\chain.log"
function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm:ss') $m" | Out-File -Append -Encoding ascii $log }
function Run($cmd, $out) { cmd /c "$cmd > `"$out`" 2>&1"; return $LASTEXITCODE }
$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:PYTHONIOENCODING = "utf-8"
while (-not (Select-String -Path "$O\synth\render.log" -Pattern "XONG RENDER" -Quiet -ErrorAction SilentlyContinue)) { Start-Sleep 60 }
Log "BAT DAU CHUOI MO PHONG (render xong)"
$rc = Run "python -P $S\synth_compose.py 3000" "$O\synth_compose.log"; Log "ghep anh rc=$rc"
$rc = Run "python -P $S\train_obj.py --data E:/firesmoke_obj/data/data_S.yaml --name S_26l" "$O\train_S.log"; Log "train S rc=$rc"
$T0 = "$O\runs\wise\theta0.pt"
$W = "$O\runs\S_26l\weights\best.pt"
$cands = "theta0=$T0 S=$W"
foreach ($a in @("0.25", "0.5", "0.75")) {
  Run "python -P $S\wise.py $T0 $W $a $O\runs\wise\S_w$a.pt" "$O\wise_S_$a.log" | Out-Null
  $cands += " S_w$a=$O\runs\wise\S_w$a.pt"
}
Copy-Item "$O\model_choice.json" "$O\model_choice_B.json" -ErrorAction SilentlyContinue
$rc = Run "python -P $S\select_model.py $cands" "$O\select_model_S.log"; Log "chon mo hinh S rc=$rc"
Copy-Item "$O\model_choice.json" "$O\model_choice_S.json"
foreach ($n in @("S", "S_w0.25", "S_w0.5", "S_w0.75")) {
  $w = if ($n -eq "S") { $W } else { "$O\runs\wise\$n.pt" }
  Run "python -P $S\predict_systems.py ft:$w --name $n" "$O\pred_$n.log" | Out-Null
  Run "python -P $S\predict_systems.py ft:$w --clip --name ${n}_clip" "$O\pred_${n}_c.log" | Out-Null
  Run "python -P $S\predict_systems.py ft:$w --sahi --clip --name ${n}_sahi_clip" "$O\pred_${n}_sc.log" | Out-Null
}
Run "python -P $S\eval_objects.py yoloe640_clip B B_clip B_sahi_clip B_w0.75_clip S S_clip S_sahi_clip S_w0.25_clip S_w0.5_clip S_w0.75_clip" "$O\eval_S.txt" | Out-Null
Log "HET CHUOI MO PHONG"
