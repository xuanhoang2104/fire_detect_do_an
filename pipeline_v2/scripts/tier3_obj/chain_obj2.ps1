# Chuoi DO VAT ban 2 (17/10/2026). ASCII only. Thay cho chain_obj.ps1 + chain_post.ps1 (da dung 01:3x).
# Cho thay luu box tho xong (teacher_raw.log "XONG BOX THO") -> chinh bo loc tren BO DEV -> ghi nhan -> bo B (chi anh do thay
# khoanh, KHONG anh cong khai) -> train B (dong bang backbone, LR 1e-4, 20 ep) -> WiSE alpha .25/.5/.75 -> chon tren 4 khung dev
# Ezviz khoanh tay (select_model.py) -> cham tat ca tren bo do. Log chain.log, ket thuc "HET CHUOI DO VAT 2".
$S = "E:\firesmoke_obj\scripts"
$O = "E:\firesmoke_obj"
$log = "$O\chain.log"
function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm:ss') $m" | Out-File -Append -Encoding ascii $log }
function Run($cmd, $out) { cmd /c "$cmd > `"$out`" 2>&1"; return $LASTEXITCODE }
$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:PYTHONIOENCODING = "utf-8"
while (-not (Select-String -Path "$O\teacher_raw.log" -Pattern "XONG BOX THO" -Quiet)) { Start-Sleep 120 }
Log "BAT DAU CHUOI DO VAT 2 (box tho xong)"
$rc = Run "python -P $S\apply_filter.py --tune" "$O\filter_tune.log"; Log "chinh bo loc rc=$rc"
$rc = Run "python -P $S\apply_filter.py --write" "$O\filter_write.log"; Log "ghi nhan rc=$rc"
$rc = Run "python -P $S\make_dataset.py --dom 1 --tag _B" "$O\make_B.log"; Log "bo B rc=$rc"
$rc = Run "python -P $S\train_obj.py --data E:/firesmoke_obj/data/data_B.yaml --name B_26l" "$O\train_B.log"; Log "train B rc=$rc"
$T0 = "$O\runs\wise\theta0.pt"
$B = "$O\runs\B_26l\weights\best.pt"
$cands = "theta0=$T0 B=$B"
foreach ($a in @("0.25", "0.5", "0.75")) {
  Run "python -P $S\wise.py $T0 $B $a $O\runs\wise\B_w$a.pt" "$O\wise_B_$a.log" | Out-Null
  $cands += " B_w$a=$O\runs\wise\B_w$a.pt"
}
$rc = Run "python -P $S\select_model.py $cands" "$O\select_model.log"; Log "chon mo hinh rc=$rc (model_choice.json)"
foreach ($n in @("B", "B_w0.25", "B_w0.5", "B_w0.75")) {
  $w = if ($n -eq "B") { $B } else { "$O\runs\wise\$n.pt" }
  Run "python -P $S\predict_systems.py ft:$w --name $n" "$O\pred_$n.log" | Out-Null
  Run "python -P $S\predict_systems.py ft:$w --clip --name ${n}_clip" "$O\pred_${n}_c.log" | Out-Null
  Run "python -P $S\predict_systems.py ft:$w --sahi --clip --name ${n}_sahi_clip" "$O\pred_${n}_sc.log" | Out-Null
}
Run "python -P $S\eval_objects.py yoloe640_clip smoke llmdet_sahi_clip A_26l A_w0.5 B B_clip B_sahi_clip B_w0.25 B_w0.25_clip B_w0.5 B_w0.5_clip B_w0.5_sahi_clip B_w0.75 B_w0.75_clip" "$O\eval_final.txt" | Out-Null
Log "HET CHUOI DO VAT 2"
