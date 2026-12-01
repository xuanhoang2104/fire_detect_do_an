# Tài liệu tham khảo

Danh mục mọi bài báo, bộ dữ liệu và tiêu chuẩn mà bộ slide báo cáo và các tài liệu trong `docs/`
đang trích dẫn. Tra cứu và kiểm tra DOI ngày 22/09/2026.

Quy ước trạng thái:

- **Đã tra** — thông tin trích dẫn và DOI đã đối chiếu với trang của nhà xuất bản hoặc kho dữ liệu.
- **Chỉ đọc tóm tắt** — số liệu lấy từ phần tóm tắt, chưa đọc toàn văn. Nên đọc toàn văn trước khi
  đưa con số vào báo cáo cuối.
- **Chưa tra** — mới có tên bài trong `docs/06_literature_review.md`, chưa kiểm tra DOI.

---

## 1. Bài báo gắn với bộ dữ liệu

| # | Trích dẫn | DOI | Dùng ở slide | Trạng thái |
|---|---|---|---|---|
| [1] | de Venâncio, P. V. A. B., Lisboa, A. C., & Barbosa, A. V. (2022). An automatic fire detection system based on deep convolutional neural networks for low-power, resource-constrained devices. *Neural Computing and Applications*, 34, 15349–15368. | [10.1007/s00521-022-07467-z](https://doi.org/10.1007/s00521-022-07467-z) | 3, 4 | Đã tra · chỉ đọc tóm tắt |
| [2] | de Venâncio, P. V. A. B., Campos, R. J., Rezende, T. M., Lisboa, A. C., & Barbosa, A. V. (2023). A hybrid method for fire detection based on spatial and temporal patterns. *Neural Computing and Applications*, 35(13), 9349–9361. | [10.1007/s00521-023-08260-2](https://doi.org/10.1007/s00521-023-08260-2) | 4, 24 | Đã tra · chỉ đọc tóm tắt |
| [3] | Peng, B., & Kim, T.-K. (2025). YOLO-HF: Early detection of home fires using YOLO. *IEEE Access*, 13, 79451–79466. | [10.1109/ACCESS.2025.3566907](https://doi.org/10.1109/ACCESS.2025.3566907) | 3, 4 | Đã tra · chỉ đọc tóm tắt |

**Con số đã dùng trên slide, lấy từ đâu:**

- [1] Giảm tới 83,60% chi phí tính toán và 83,86% bộ nhớ mà không giảm hiệu năng; thử trên Raspberry Pi 4. Nguồn: tóm tắt bài báo.
- [2] Nối YOLOv5s với hai kỹ thuật thời gian trên 30 khung, TPT (độ bền vững) và AVT (biến thiên diện
  tích). Giảm tỉ lệ báo nhầm mà không ảnh hưởng đáng kể tới tỉ lệ phát hiện đúng hay thời gian xử lý.
  Nguồn: tóm tắt bài báo và mã nguồn của tác giả. Bài này không nêu con số giảm báo nhầm trong phần tóm tắt.
- [3] Recall +4,6%, mAP50 +2,8%, mAP50-95 +4,2% so với các mô hình hiện có. Nguồn: tóm tắt bài báo.

## 2. Bộ dữ liệu

| # | Trích dẫn | DOI hoặc địa chỉ | Dùng ở slide | Trạng thái |
|---|---|---|---|---|
| [4] | de Venâncio, P. V. A. B. và cộng sự. *D-Fire Dataset* (DFireDataset). Kho GitHub. Khi dùng phải trích kèm bài [1]. | [github.com/gaia-solutions-on-demand/DFireDataset](https://github.com/gaia-solutions-on-demand/DFireDataset) | 3, 9 | Đã tra |
| [5] | Peng, B., & Kim, T.-K. *Home-fire dataset*. Kho GitHub. Khi dùng phải trích kèm bài [3]. | [github.com/PengBo0/Home-fire-dataset](https://github.com/PengBo0/Home-fire-dataset) | 3, 9 | Đã tra |
| [6] | Putra, A. K. (2025). *Indoor Fire Smoke Dataset* (Version v1) [Data set]. Zenodo. Giấy phép CC-BY-4.0. | [10.5281/zenodo.15826133](https://doi.org/10.5281/zenodo.15826133) | 3, 9 | Đã tra · không có bài báo đi kèm |

## 3. Bài báo so sánh ở phần đóng góp và cơ sở lý thuyết

| # | Trích dẫn | DOI | Dùng ở slide | Trạng thái |
|---|---|---|---|---|
| [7] | Ahn, Y., Choi, H., & Kim, B. S. (2023). Development of early fire detection model for buildings using computer vision-based CCTV. *Journal of Building Engineering*, 65, 105647. | [10.1016/j.jobe.2022.105647](https://doi.org/10.1016/j.jobe.2022.105647) | 24 | Đã tra · đã đọc toàn văn |
| [8] | Zedda, L., Loddo, A., & Di Ruberto, C. (2024). FIRESTART: Fire ignition recognition with enhanced smoothing techniques and real-time tracking. In G. L. Foresti, A. Fusiello, & E. Hancock (Eds.), *Image Analysis and Processing – ICIAP 2023 Workshops* (LNCS Vol. 14365, pp. 282–293). Springer. | [10.1007/978-3-031-51023-6_24](https://doi.org/10.1007/978-3-031-51023-6_24) | 24 | Đã tra · đã đọc toàn văn |
| [9] | Gragnaniello, D., Greco, A., Sansone, C., & Vento, B. (2024). ONFIRE 2023 Contest: What did we learn about real-time fire detection from cameras? *Journal of Ambient Intelligence and Humanized Computing*. | [10.1007/s12652-024-04939-z](https://doi.org/10.1007/s12652-024-04939-z) | Lời nói, bộ chỉ số đánh giá | Đã tra · đã đọc toàn văn |
| [10] | FM Approvals. *Class Number 3232* — tiêu chuẩn phê duyệt đầu báo cháy dạng video. Trích gián tiếp qua bài [7]. | — | 24 | Chưa đọc bản gốc |

> ⚠️ Bài [8] ghi năm 2024 theo sách kỷ yếu, trong khi `docs/06_literature_review.md` và slide ghi 2023
> theo năm hội nghị. Trong báo cáo chọn một cách và dùng thống nhất. Theo chuẩn APA thì ghi năm xuất bản, tức 2024.

## 3b. Baseline 2025 (slide 3 và 16 của Review 2, thay các bài 2023)

| # | Trích dẫn | DOI | Dùng ở slide | Trạng thái |
|---|---|---|---|---|
| [12] | Gragnaniello, D., Greco, A., Sansone, C., & Vento, B. (2025). FLAME: Fire detection in videos combining a deep neural network with a model-based motion analysis. *Neural Computing and Applications*, 37(8), 6181–6197. | [10.1007/s00521-024-10963-z](https://doi.org/10.1007/s00521-024-10963-z) | 3, 16 | Đã tra · chỉ đọc tóm tắt |
| [13] | Gragnaniello, D., Greco, A., Sansone, C., & Vento, B. (2025). FOCUS: Improving fire detection on videos by scenario adaptation. *Image and Vision Computing*. | [10.1016/j.imavis.2025.105679](https://doi.org/10.1016/j.imavis.2025.105679) | 3, 16 | Đã tra · chỉ đọc tóm tắt |
| [14] | Jiang, Liu, Han, & Xiao (2025). YOLOv11-CHBG: A lightweight fire detection model. *Fire*, 8(9), 338. | [10.3390/fire8090338](https://doi.org/10.3390/fire8090338) | 3, 16 | Đã tra · chỉ đọc tóm tắt |

**Con số đã dùng trên slide, lấy từ đâu (tra 29/10/2026):**

- [12] Bộ phát hiện sâu cho recall cao, sau đó phân tích chuyển động theo mô hình để loại ứng viên ở nền và ứng viên
  chuyển động khác lửa; chạy thời gian thực trên thiết bị nhúng. Tóm tắt không nêu tên mạng phát hiện.
- [13] Ba bước: phát hiện vùng lửa → lọc ứng viên bằng phân tích chuyển động → mô hình thị giác–ngôn ngữ xác nhận
  cảnh báo theo kiến thức về từng cảnh quay. Chưa xác minh được số liệu.
- [14] YOLOv11 thêm C3K2-HFERB (backbone), BiAdaGLSA (neck), SEAM (head); mAP@0.5 78,4% trên D-Fire; ít hơn
  30,8% tham số so với YOLOv11.
- [3] YOLO-HF (2025) vẫn dùng như mục 1.

> Bài gần cách làm của nhóm nhất tìm được là **STV-FSANet** (Ghimire và cộng sự, *Sensors* 26(15):4970, 2026,
> DOI 10.3390/s26154970): YOLO11l → nối vệt theo IoU → GRU hai nhánh (hình ảnh + hình học) phân loại cả vệt là
> lửa / khói / báo nhầm. Bài ra năm 2026 nên không đưa vào nhóm baseline 2025; dùng để trả lời hỏi đáp.

## 4. Tài liệu đã tra nhưng không được dùng làm mốc so sánh

| # | Trích dẫn | DOI | Lý do không dùng |
|---|---|---|---|
| [11] | Sozol, M. S. S., Mondal, M. R. H., & Thamrin, A. H. (2025). Indoor fire and smoke detection based on optimized YOLOv5. *PLOS One*. | [10.1371/journal.pone.0322052](https://doi.org/10.1371/journal.pone.0322052) | Dùng bộ "Indoor FS" trên HuggingFace, chia 80/10/10. Đây là bộ khác với [6], dù cũng có 5.000 ảnh trong nhà. Không lấy mAP 92,1% của họ để so với kết quả của nhóm. |

## 5. Nên đọc tiếp (chưa tra DOI)

Lấy từ `docs/06_literature_review.md` mục 4. Kiểm tra DOI trước khi đưa vào báo cáo.

- Xie, Y., Zhu, J., Cao, Y., Zhang, Y., Feng, D., Zhang, Y., & Chen, M. (2020). Efficient video fire
  detection exploiting motion-flicker-based dynamic features and deep static features. *IEEE Access*, 8,
  81904–81917. **Nên đọc sớm**: bài này cũng dùng đặc trưng nhấp nháy, có thể chạm vào đóng góp số 1 ở slide 24.
- Almeida, J. S., Huang, C., Nogueira, F. G., Bhatia, S., & de Albuquerque, V. H. C. (2022).
  EdgeFireSmoke: A novel lightweight CNN model for real-time video fire–smoke detection. *IEEE
  Transactions on Industrial Informatics*, 18(11), 7889–7898.

---

## BibTeX

Dán vào file `.bib` nếu viết báo cáo bằng LaTeX, hoặc nhập vào Zotero hay Mendeley.

```bibtex
@article{devenancio2022dfire,
  author  = {de Ven{\^a}ncio, Pedro Vin{\'i}cius Almeida Borges and Lisboa, Adriano Chaves and Barbosa, Adriano Vilela},
  title   = {An automatic fire detection system based on deep convolutional neural networks for low-power, resource-constrained devices},
  journal = {Neural Computing and Applications},
  year    = {2022},
  volume  = {34},
  pages   = {15349--15368},
  doi     = {10.1007/s00521-022-07467-z}
}

@article{devenancio2023hybrid,
  author  = {de Ven{\^a}ncio, Pedro Vin{\'i}cius Almeida Borges and Campos, Roger J{\'u}nio and Rezende, Tamires Martins and Lisboa, Adriano Chaves and Barbosa, Adriano Vilela},
  title   = {A hybrid method for fire detection based on spatial and temporal patterns},
  journal = {Neural Computing and Applications},
  year    = {2023},
  volume  = {35},
  number  = {13},
  pages   = {9349--9361},
  doi     = {10.1007/s00521-023-08260-2}
}

@article{peng2025yolohf,
  author  = {Peng, Bo and Kim, Tae-Kook},
  title   = {{YOLO-HF}: Early Detection of Home Fires Using {YOLO}},
  journal = {IEEE Access},
  year    = {2025},
  volume  = {13},
  pages   = {79451--79466},
  doi     = {10.1109/ACCESS.2025.3566907}
}

@misc{dfire_dataset,
  author       = {de Ven{\^a}ncio, Pedro Vin{\'i}cius Almeida Borges and others},
  title        = {{D-Fire} Dataset},
  howpublished = {\url{https://github.com/gaia-solutions-on-demand/DFireDataset}},
  note         = {Truy cập 22/09/2026}
}

@misc{homefire_dataset,
  author       = {Peng, Bo and Kim, Tae-Kook},
  title        = {Home-fire dataset},
  howpublished = {\url{https://github.com/PengBo0/Home-fire-dataset}},
  note         = {Truy cập 22/09/2026}
}

@dataset{putra2025indoor,
  author    = {Putra, Arya Krisna},
  title     = {Indoor Fire Smoke Dataset},
  year      = {2025},
  version   = {v1},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.15826133}
}

@article{ahn2023early,
  author  = {Ahn, Y. and Choi, H. and Kim, B. S.},
  title   = {Development of early fire detection model for buildings using computer vision-based {CCTV}},
  journal = {Journal of Building Engineering},
  year    = {2023},
  volume  = {65},
  pages   = {105647},
  doi     = {10.1016/j.jobe.2022.105647}
}

@inproceedings{zedda2024firestart,
  author    = {Zedda, L. and Loddo, A. and Di Ruberto, C.},
  title     = {{FIRESTART}: Fire Ignition Recognition with Enhanced Smoothing Techniques and Real-Time Tracking},
  booktitle = {Image Analysis and Processing -- ICIAP 2023 Workshops},
  editor    = {Foresti, G. L. and Fusiello, A. and Hancock, E.},
  series    = {Lecture Notes in Computer Science},
  volume    = {14365},
  pages     = {282--293},
  publisher = {Springer},
  year      = {2024},
  doi       = {10.1007/978-3-031-51023-6_24}
}

@article{gragnaniello2024onfire,
  author  = {Gragnaniello, D. and Greco, A. and Sansone, C. and Vento, B.},
  title   = {{ONFIRE} 2023 Contest: what did we learn about real-time fire detection from cameras?},
  journal = {Journal of Ambient Intelligence and Humanized Computing},
  year    = {2024},
  doi     = {10.1007/s12652-024-04939-z}
}
```

> Với bài [7], [8], [9] mới có chữ viết tắt tên tác giả. Nếu nhà trường yêu cầu tên đầy đủ, mở trang
> DOI để lấy đúng tên, đừng tự đoán.
