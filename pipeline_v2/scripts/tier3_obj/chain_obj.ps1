# Chuoi DO VAT Tier 3 (16/10/2026). ASCII only (PS 5.1). Log: E:\firesmoke_obj\chain.log ; ket thuc "HET CHUOI DO VAT".
# A = fine-tune YOLOE-26l chi anh cong khai (+ ban sao IR/meo goc rong); B = A + anh dung mien nhan gia (LLMDet + CLIP, loc chat).
# Quy tac chon A/B (chot truoc): mAP50 tren val_B (canh 02/12-13, 03/07-08 + 400 anh cong khai); bo do chi de BAO CAO.
$S = "E:\firesmoke_obj\scripts"
$O = "E:\firesmoke_obj"
$log = "$O\chain.log"
function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm:ss') $m" | Out-File -Append -Encoding ascii $log }
function Run($cmd, $out) { cmd /c "$cmd > `"$out`" 2>&1"; return $LASTEXITCODE }
$env:PYTORCH_CUDA_ALLOC_CONF = "expandable_segments:True"
$env:TF_CPP_MIN_LOG_LEVEL = "3"
$env:PYTHONIOENCODING = "utf-8"
Log "BAT DAU CHUOI DO VAT"

$A = "$O\runs\A_26l\weights\best.pt"
if (-not (Test-Path $A)) {
  $rc = Run "python -P $S\train_obj.py --data E:/firesmoke_obj/data/data_A.yaml --name A_26l" "$O\train_A.log"
  Log "train A xong rc=$rc"
}
Run "python -P $S\predict_systems.py ft:$A --name A_26l" "$O\pred_A.log" | Out-Null
Run "python -P $S\predict_systems.py ft:$A --clip --name A_26l_clip" "$O\pred_A2.log" | Out-Null
Run "python -P $S\predict_systems.py ft:$A --sahi --name A_26l_sahi" "$O\pred_A3.log" | Out-Null
Run "python -P $S\predict_systems.py ft:$A --sahi --clip --name A_26l_sahi_clip" "$O\pred_A4.log" | Out-Null
Run "python -P $S\eval_objects.py yoloe640_clip llmdet_sahi_clip A_26l A_26l_clip A_26l_sahi A_26l_sahi_clip" "$O\eval_A.txt" | Out-Null
Log "danh gia A xong (eval_A.txt)"

while (-not (Test-Path "$O\data\dom_index.json")) { Start-Sleep 60 }
$rc = Run "python -P $S\teacher_label.py" "$O\teacher.log"
Log "nhan gia xong rc=$rc"
$rc = Run "python -P $S\make_dataset.py --dom 1 --tag _B" "$O\make_B.log"
Log "bo B xong rc=$rc"
$B = "$O\runs\B_26l\weights\best.pt"
$rc = Run "python -P $S\train_obj.py --data E:/firesmoke_obj/data/data_B.yaml --name B_26l" "$O\train_B.log"
Log "train B xong rc=$rc"
Run "python -P $S\val_on.py $A E:/firesmoke_obj/data/data_B.yaml $O\valB_A.json" "$O\valB_A.log" | Out-Null
Run "python -P $S\val_on.py $B E:/firesmoke_obj/data/data_B.yaml $O\valB_B.json" "$O\valB_B.log" | Out-Null
Run "python -P $S\predict_systems.py ft:$B --name B_26l" "$O\pred_B.log" | Out-Null
Run "python -P $S\predict_systems.py ft:$B --clip --name B_26l_clip" "$O\pred_B2.log" | Out-Null
Run "python -P $S\predict_systems.py ft:$B --sahi --name B_26l_sahi" "$O\pred_B3.log" | Out-Null
Run "python -P $S\predict_systems.py ft:$B --sahi --clip --name B_26l_sahi_clip" "$O\pred_B4.log" | Out-Null
Run "python -P $S\eval_objects.py yoloe640_clip llmdet_sahi_clip A_26l A_26l_clip A_26l_sahi A_26l_sahi_clip B_26l B_26l_clip B_26l_sahi B_26l_sahi_clip" "$O\eval_AB.txt" | Out-Null
Log "HET CHUOI DO VAT"
