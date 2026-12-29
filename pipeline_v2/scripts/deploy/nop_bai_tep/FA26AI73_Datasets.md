# FA26AI73 – Datasets and links

The datasets are not uploaded with this submission. The public datasets can be downloaded from the links below. Their roles and sizes are in Table IV.2 and Table IV.3 of the thesis.

## Public datasets

| Dataset | Use in the project | Link |
|---|---|---|
| D-Fire (de Venâncio et al., 2022) | Tier 1 training, validation and test images (21,527 images) | https://github.com/gaia-solutions-on-demand/DFireDataset |
| Home-fire (Peng & Kim, 2025) | Tier 1 training, validation and test images (6,500 images) | https://github.com/PengBo0/Home-fire-dataset |
| DeepQuestAI Fire-Smoke-Dataset | 839 fire-free images for fine-tuning | https://github.com/DeepQuestAI/Fire-Smoke-Dataset |
| FireNet (Jadon et al., 2019) | Fire-free validation videos; fire-free background images | https://github.com/arpit-jadon/FireNet-LightWeight-Network-for-Fire-Detection |
| VisiFire (Töreyin et al.) | Fire-free validation videos | http://signal.ee.bilkent.edu.tr/VisiFire/Demo/SampleClips.html |
| KMU fire and smoke videos (Ko et al., 2011) | Fire-free validation videos | https://doi.org/10.1109/TCSVT.2011.2157190 |
| FIRESENSE (Grammalidis et al., 2017) | DEV video set (49 videos) | https://doi.org/10.5281/zenodo.836749 |
| UL FSRI Fire Investigation | Validation kitchens, house-fire frames for fine-tuning, DEV camera views, HOLDOUT and HOLDOUT 2 | https://fireinvestigation.fsri.org |
| FASDD (Wang et al., 2025) | Independent test, report only | https://doi.org/10.1080/10095020.2024.2347922 |
| MmodalFire (Jia et al., 2026) | Independent test, 28 laboratory videos | https://doi.org/10.1038/s41597-026-06810-6 |
| NIST Fire Calorimetry Database | Independent test, 17 videos with flames | https://doi.org/10.18434/mds2-2314 |
| COCO and LVIS | Hard negative images; NEG_DEV false-alarm check | https://cocodataset.org · https://www.lvisdataset.org |
| Open Images V7 and LVIS | Images for the Tier 3 object detector | https://storage.googleapis.com/openimages/web/index.html |

## Data created by the team

- **EZVIZ team videos** (48 videos, CS-H1c camera, 1920 × 1080, 15 fps): metadata in `FA26AI73_Dataset_Metadata.xlsx`.
- **Generated data**: occlusion, camera-defect, pseudo-NIR and synthetic IR images, FSRI camera-view cuts, DEV and held-out video lists, and the leakage-aware split lists.

The team's own data is kept on the team Google Drive (`uploads/Cuong/du_lieu_tao_ra/` and `uploads/Cuong/firesmoke_data/work/`) and is available on request.

## Code

- Repository: https://github.com/xuanhoang2104/fire_detect_do_an, branch `Cuong`. This is the usage version: the FireWatch app and the detection package.
- The full source code, including the research pipeline, is in `FA26AI73_SourceCode.zip`.
