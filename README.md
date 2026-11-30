# Day 16 · Đề A · Tìm thêm ảnh có người nhỏ bị bỏ sót

Tìm thêm ảnh chứa người nhỏ mà mô hình đã bỏ sót. So sánh cách tìm của nhóm với chọn ngẫu nhiên. Đây là bài làm theo nhóm.

## Nộp bài theo 4 bước

1. Sao chép cả thư mục mẫu của đề A. Giữ nguyên tên tệp và tiêu đề cột CSV.
2. Mở `submission.json`. Điền mã nhóm vào `group_id` và cấu hình thử nghiệm vào mục `protocol`. Giữ nguyên `schema` và `track`. Đổi `status` thành `completed` nếu đã hoàn thành, hoặc `partial` nếu nộp phần đã làm. Với bài chạy lỗi, ghi bước lỗi, log và hướng sửa trong báo cáo.
3. Điền `data_manifest.csv` và các bảng trong `evidence/` rồi lưu CSV dạng UTF-8. Hoàn thành phần **Khung báo cáo nộp bài** bên dưới.
4. Chuẩn bị một link repo hoặc notebook mà người chấm có quyền xem. Đặt README, JSON và CSV cùng bài nộp. Nếu dùng notebook, đính kèm hoặc liên kết tới các tệp minh chứng từ notebook. Xem thông báo của Lab Coach về kênh nộp, thời hạn và ai cần gửi link.

## Cách làm và ghi kết quả

- Trong `protocol.target_failure`, định nghĩa người nhỏ và thế nào là một ca bỏ sót. Nếu dùng mô hình phát hiện, ghi phiên bản, ngưỡng tin cậy và ngưỡng IoU (độ chồng giữa hai khung bao) dùng để xác minh.
- Chọn cùng `K` ảnh từ cùng kho ứng viên cho hai cách. Dùng chọn ngẫu nhiên làm đối chứng. Tách tập dùng để phát triển phương pháp khỏi kho ứng viên. Nếu giả lập kho chưa gán nhãn, chỉ mở nhãn sau khi đã chốt danh sách.
- Điền `evidence/selected.csv`. Đặt `method=baseline` cho chọn ngẫu nhiên và `method=proposed` cho cách của nhóm. Đánh `rank` từ 1 đến `K` riêng cho mỗi cách. `verified=true` khi ảnh có lỗi mục tiêu đã xác minh, `false` khi đã kiểm và ảnh không có lỗi đó.
- Báo tỷ lệ ảnh có lỗi mục tiêu cho từng cách và mức chênh theo điểm phần trăm. Nếu đối chứng bằng 0, chỉ báo chênh lệch. Minh họa ít nhất **3 ảnh** đúng hoặc sai bằng tư liệu được phép chia sẻ.

## Các cột dễ nhầm

| Trường                        | Cách điền                                                                                                                                                                                                                                                                                  |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `group_id`                    | Trong `submission.json` là mã **nhóm học viên**. Trong `data_manifest.csv` là mã **cảnh, chuyến, phiên thu hoặc người tham gia** dùng để gom mẫu liên quan. Dùng `unknown` khi chưa xác định.                                                                                              |
| `sample_id`, `source_item_id` | `sample_id` là mã nhóm đặt để nối manifest với các bảng minh chứng. `source_item_id` là mã mẫu tại nguồn.                                                                                                                                                                                  |
| `role`                        | `train` = huấn luyện, `dev` = phát triển, `pool` = kho ứng viên hoặc nguồn đang phân tích, `test` = kiểm tra độc lập, `excluded` = loại khỏi thử nghiệm. Mẫu trong danh sách đã chọn phải thuộc `pool`. Tách các nhóm mẫu liên quan khi chúng thuộc những tập cần độc lập.                 |
| Quyền sử dụng                 | Ghi nguồn, URL, giấy phép hoặc điều khoản dùng, mục đích dùng, ngày và người kiểm quyền. `rights_status` dùng `allowed`, `review` hoặc `blocked`. `share_allowed` dùng `yes`, `no` hoặc `review`. Đưa mẫu chưa rõ quyền dùng vào `excluded`. Chỉ chia sẻ tư liệu gốc khi có quyền chia sẻ. |
| `seed`, `reference`           | `seed` là số nguyên để có thể lặp lại lựa chọn ngẫu nhiên. Dùng `null` cho cách chạy tất định. `reference` ghi vị trí bằng chứng đã kiểm trong báo cáo hoặc tệp được phép chia sẻ. Các cờ trong CSV dùng `true` hoặc `false`.                                                              |

## Ví dụ điền mẫu

Các ID, số liệu và nguồn dưới đây là dữ liệu giả lập. Khi nộp, thay bằng dữ liệu của nhóm.

`submission.json`

```json
{
  "schema": "day16-codex-v1",
  "group_id": "NHOM-DEMO",
  "track": "A",
  "status": "completed",
  "protocol": {
    "pool": "kho-demo-v1",
    "evaluation_unit": "image",
    "baseline": {
      "name": "Lấy mẫu ngẫu nhiên",
      "seed": 16
    },
    "proposed": {
      "name": "Tìm ảnh tương tự",
      "seed": null
    },
    "split_rule": "Tách tập dev khỏi kho ứng viên theo cảnh.",
    "verification_rule": "Đối chiếu nhãn gốc và dự đoán sau khi khóa danh sách. Ngưỡng tin cậy 0,30 và IoU 0,50.",
    "k": 2,
    "target_failure": "Ảnh có ít nhất một người cao dưới 32 px mà detector bỏ sót."
  }
}
```

`data_manifest.csv` minh họa một dòng. Thêm một dòng cho mỗi mẫu dùng trong các bảng minh chứng.

```csv
sample_id,source_name,source_url,source_version,source_item_id,access_date,license_ref,rights_status,approved_use,rights_checked_on,rights_checked_by,share_allowed,transformations,checksum,role,group_id
img-01,DuLieuDemo,https://example.org/day16-demo,v1,goc-01,2026-11-29,Giay-phep-demo,allowed,lab,2026-11-29,Nguoi-kiem-demo,no,none,,pool,scene-01
```

`evidence/selected.csv`

```csv
method,rank,sample_id,verified,reference
baseline,1,img-02,false,README.md
baseline,2,img-03,false,README.md
proposed,1,img-01,true,README.md
proposed,2,img-02,false,README.md
```

Kết quả ví dụ: đối chứng 0/2, cách của nhóm 1/2, chênh lệch **+50 điểm phần trăm**.

## Khung báo cáo nộp bài

Điền nội dung thật dưới từng mục sau.

### Vấn đề và nghiên cứu

**Phạm vi.** Detector `yolo26n` hay bỏ sót người ở xa, chỉ cao vài chục pixel. Nhóm tìm trong một kho ảnh những ảnh có lỗi này để ưu tiên gán nhãn và kiểm tra, rồi so với chọn ngẫu nhiên.

- **Người nhỏ:** hộp nhãn person (`iscrowd=0`) cao từ 8 đến dưới 32 px ở kích thước ảnh gốc.
- **Bỏ sót:** không ghép được 1-1 với dự đoán nào của `yolo26n` @640 (ultralytics 8.4.215, conf ≥ 0,30) ở IoU ≥ 0,50.
- **Ảnh có lỗi mục tiêu:** có ít nhất một người nhỏ bị bỏ sót theo nhãn, và người xem ảnh xác nhận.

**Giả thuyết.** Chỗ một model mạnh hơn, chạy ở độ phân giải cao hơn, thấy người nhỏ mà `yolo26n` không thấy là chỗ `yolo26n` hay bỏ sót. Vì vậy 50 ảnh có độ bất đồng cao nhất sẽ có tỷ lệ lỗi cao hơn 50 ảnh ngẫu nhiên.

**Tài liệu tham khảo.**

- Brust, Käding, Denzler, [Active Learning for Deep Object Detection](https://arxiv.org/abs/1809.09875): đề xuất các độ đo bất định để chọn ảnh chưa gán nhãn cho detector. Nhóm theo cùng ý tưởng xếp hạng ảnh trước khi có nhãn, nhưng lấy tín hiệu từ bất đồng giữa hai model và hộp điểm thấp.
- Akyon, Altinuc, Temizel, [Slicing Aided Hyper Inference](https://arxiv.org/abs/2202.06934): vật nhỏ có ít pixel nên detector thường khó phát hiện, suy luận theo lát cắt giúp tăng AP. Đây là cơ sở để model phụ chạy ở @1280. Nhóm tăng độ phân giải đầu vào, không cắt lát.

**Lý do chọn phương pháp.** Không cần nhãn của kho, không cần huấn luyện, chạy được trên CPU, và tất định nên chạy lại ra đúng danh sách.

**Cách tính điểm.** Mỗi ảnh gom hai loại ứng viên cao từ 8 đến dưới 32 px:

1. Hộp của `yolo26s` @1280 (conf ≥ 0,05) không trùng hộp `yolo26n` nào có conf ≥ 0,30 (IoU < 0,50).
2. Hộp của chính `yolo26n` có conf từ 0,05 đến dưới 0,30.

Điểm ảnh là **tổng conf** của các ứng viên (`sum`). Công thức được chọn trên `dev` trong ba phương án:

| Công thức        | P@13  | P@25  |
| ---------------- | ----- | ----- |
| `max`            | 10/13 | 13/25 |
| **`sum`** (chọn) | 11/13 | 14/25 |
| `noisy_or`       | 11/13 | 14/25 |

`sum` và `noisy_or` hòa hoàn toàn. Quy tắc viết trước chưa nêu trường hợp này, nên code lấy công thức đứng trước. Dev chỉ có 17/200 ảnh lỗi, chênh 1 ảnh giữa các công thức chưa đủ để kết luận cách nào tốt hơn.

### Dữ liệu và quyền sử dụng

Nhóm dùng một phần **COCO val2017** vì dữ liệu có ảnh đời thường với nhiều người nhỏ và nhãn hộp để đối chiếu với dự đoán. Đây là dữ liệu có sẵn, nhóm không tự thu thập ảnh. Đơn vị đánh giá là **ảnh**, không phải số hộp hay số người.

Danh sách 5.000 ID ảnh được sắp xếp rồi xáo trộn bằng seed 16, lấy 1.050 ảnh mà không lọc theo nhãn. Phân chia trong [split.csv](artifacts/split.csv):

| Tập                      | Số ảnh | Mục đích                                          |
| ------------------------ | -----: | ------------------------------------------------- |
| `dev`                    |    200 | So sánh công thức điểm và phát triển phương pháp  |
| `pool`                   |    800 | Kho chung để hai phương pháp chọn ảnh             |
| Dự phòng, ghi `excluded` |     50 | Bù ảnh gần trùng nếu cần; không tham gia đánh giá |

Nhóm kiểm pHash 64 bit, ngưỡng Hamming ≤ 6 và gom cụm gần trùng. Không phát hiện cụm trong 1.050 ảnh đã dùng, nên không cần ảnh bù; `group_id` là `unknown`. COCO không cung cấp mã cảnh ở đây, vì vậy bước này không bảo đảm mọi ảnh khác nhau về cảnh hoặc thời điểm chụp.

Mỗi phương pháp chọn K=50 từ cùng pool. Hai danh sách trùng 3 ảnh, nên [manifest](data_manifest.csv) có **97 ảnh duy nhất**. Danh sách được khóa tại tag [selection-locked](https://github.com/MHuy21/K5-L2B-DAY16-QuanHuy/tree/selection-locked), commit `0cbf36c`, trước khi mở nhãn pool. SHA256 danh sách: `996bf93ff4bb2e62409d6e6b9488fb8badb6d0429be0876369e8a0be1c830e8a`. Ngày tải ghi nhận: 2026-11-30.

Quyền của từng thành phần được phân biệt như sau:

| Thành phần                    | Nguồn và phạm vi sử dụng                                                                                                                                                                                                                                                                                                            |
| ----------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Annotations COCO              | COCO Consortium công bố dưới [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), theo [điều khoản COCO](https://cocodataset.org/dataset/termsofuse.htm).                                                                                                                                                                     |
| Ảnh COCO                      | Bản quyền thuộc chủ ảnh, không mặc nhiên theo license của annotations. Manifest lưu license từng ảnh từ metadata; quyết định dùng nội bộ lab được ghi trong [rights_review.csv](artifacts/rights_review.csv), với phạm vi kiểm tra tại [ghi chú C08](artifacts/rights_review_notes.txt).                                            |
| Ultralytics / mô hình YOLO    | Thư viện dùng trong lab là Ultralytics 8.4.215; [license nguồn Ultralytics](https://github.com/ultralytics/ultralytics/blob/main/LICENSE) là AGPL-3.0. [Trang giấy phép chính thức](https://www.ultralytics.com/license) phân biệt lựa chọn AGPL và Enterprise cho phần mềm/mô hình; nhóm không phân phối weights `.pt` trong repo. |
| Ảnh minh họa trong `figures/` | Chỉ ba ảnh đã kiểm lại trang Flickr gốc ngày **2026-12-01**, đều còn công bố [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). Chú thích ghi tác giả, nguồn và thay đổi đã thực hiện.                                                                                                                                      |

Trong 97 ảnh, 29 ảnh có `share_allowed=yes` theo bộ lọc metadata của plan; đây là danh sách ứng viên để kiểm tiếp, không phải bằng chứng đã kiểm Flickr cho cả 29 ảnh. Ba ảnh công khai bên dưới được chọn sau khi đối chiếu license hiện tại và xem toàn khung để tránh khuôn mặt nhận diện rõ. Nhóm không phóng to hay trích riêng khuôn mặt. Ảnh gốc, nhãn đầy đủ, weights và bộ ảnh xem mù vẫn nằm trong `data/`, `work/` bị Git bỏ qua.

#### Ảnh minh họa đã kiểm nguồn

Màu **đỏ** là hộp GT người nhỏ chưa được M0 ghép đúng; màu **xanh** là dự đoán M0 với conf ≥ 0,30. `verified=true` xác nhận có ít nhất một lỗi mục tiêu trong ảnh, không có nghĩa mọi hộp đỏ đều đã được người xem xác nhận riêng. Các hộp được giữ như bộ ảnh đã dùng để review.

**Ca đúng 1 — `coco-000000210273`, proposed rank 2.** Cảnh giao thông có người nhỏ dọc đường. Ghép hộp tìm được 7 GT ứng viên bị sót, cao 14,95–28,94 px; người xem xác nhận ảnh có lỗi mục tiêu (`verified=true`).

![Người nhỏ dọc đường trong cảnh giao thông; hộp GT bị sót màu đỏ, M0 màu xanh](figures/coco-000000210273.jpg)

Tác giả: [toehk](https://www.flickr.com/photos/toehk/) — [ảnh gốc trên Flickr](https://www.flickr.com/photos/toehk/5336041838/), [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). **Đã vẽ thêm hộp và mã hóa lại JPEG.** Tác giả được ghi theo tên tài khoản công khai vì trường tên hiển thị có lỗi ký tự.

**Ca đúng 2 — `coco-000000433515`, proposed rank 6.** Người nhỏ nằm ở xa trên bãi cỏ; có 6 GT ứng viên bị sót, cao 13,02–25,99 px. Kết quả xác minh ở mức ảnh là `true`.

![Cảnh thả diều với người nhỏ ở xa; hộp GT bị sót màu đỏ, M0 màu xanh](figures/coco-000000433515.jpg)

Tác giả: [Chris Osborne](https://www.flickr.com/photos/45809285@N00/) — [ảnh gốc trên Flickr](https://www.flickr.com/photos/45809285@N00/4510111045/), [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). **Đã vẽ thêm hộp và mã hóa lại JPEG.**

**Ca sai — `coco-000000423617`, proposed rank 45.** GT đánh dấu 4 ứng viên bỏ sót trong khu vực cabin/kính xe; người xem trả lời `no`, nên `verified=false` theo protocol. Phân tích cụ thể ở mục bên dưới.

![Ca proposed không được xác nhận sau review, với các hộp đỏ trong khu vực cabin xe](figures/coco-000000423617.jpg)

Tác giả: [SgTransport](https://www.flickr.com/photos/sgtransport/) — [ảnh gốc trên Flickr](https://www.flickr.com/photos/sgtransport/8195678412/), [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/). **Đã vẽ thêm hộp và mã hóa lại JPEG.**

Thông tin ghi công có thể đọc bằng máy tại [figures/credits.csv](figures/credits.csv); [source_checks.json](figures/source_checks.json) lưu cách kiểm nguồn, ngày kiểm và SHA256 từng ảnh. Bằng chứng kết quả của ba ca nằm trong [verification.csv](artifacts/verification.csv).

### Cài đặt và chạy lại

**Môi trường.** Windows 11, Python 3.12.10, chỉ dùng CPU. torch 2.15.0+cpu, torchvision 0.29.2+cpu, ultralytics 8.4.215, numpy 2.5.4, opencv-python 5.0.0.93 (xem `requirements.txt`). Weights và sha256 ghi trong `artifacts/inference_meta.json`.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
git fetch --tags
```

Đặt `yolo26n.pt` và `yolo26s.pt` vào `work\`. `infer.py` dừng nếu sha256 không khớp.

| Bước | Lệnh                                      | Kết quả                                                                         |
| ---- | ----------------------------------------- | ------------------------------------------------------------------------------- |
| 1    | `python scripts/download_data.py`         | 1.050 ảnh COCO val2017 (171 MB) và tệp nhãn                                     |
| 2    | `python scripts/prepare_data.py`          | `artifacts/split.csv`, nhãn dev và pool tách riêng trong `work/`                |
| 3    | `python scripts/infer.py`                 | `artifacts/preds_m0.csv`, `preds_helper.csv`, khoảng 3–4 phút                   |
| 4    | `python scripts/test_matching.py`         | 15 test ghép hộp                                                                |
| 5    | `python scripts/score.py`                 | `artifacts/dev_tuning.csv`, chỉ dùng nhãn dev                                   |
| 6    | `python scripts/select_images.py --check` | Dựng lại danh sách và so với bản đã khóa                                        |
| 7    | `python scripts/verify.py sheet`          | Ảnh xem mù trong `work/review/`                                                 |
| 8    | `python scripts/verify.py merge`          | `artifacts/verification.csv`, `evidence/selected.csv`, `artifacts/results.json` |
| 9    | `python scripts/check_submission.py`      | Kiểm tra bài nộp                                                                |

**Bước chạy lại khi demo:** bước 6, mất vài giây. Phải in `MATCH` và sha256 `996bf93ff4bb2e62409d6e6b9488fb8badb6d0429be0876369e8a0be1c830e8a`.

### Đối chứng và kết quả

**Điều kiện so sánh.** Hai cách chọn cùng K = 50 ảnh từ cùng kho 800 ảnh. Đối chứng là `random.Random(16).sample(sorted(pool_ids), 50)`. Đơn vị đếm là **ảnh**.

**Thứ tự thực hiện.** Tham số chỉ chỉnh trên `dev` (200 ảnh, tách khỏi kho). Hai danh sách được khóa ở commit `0cbf36c` và tag `selection-locked` (17:52 ngày 30/11/2026), trước khi `verify.py` đọc nhãn pool. `verify.py` kiểm tra tag và các tệp đã khóa trước khi mở nhãn. Hai danh sách trùng 3 ảnh, tổng cộng 97 ảnh khác nhau.

| Cách chọn                       | Ảnh có lỗi đã xác minh | Tỷ lệ                  | Khoảng tin cậy Wilson 95% |
| ------------------------------- | ---------------------- | ---------------------- | ------------------------- |
| Đối chứng (ngẫu nhiên, seed 16) | 6/50                   | 12%                    | 5,6%–23,8%                |
| Đề xuất (bất đồng, `sum`)       | 39/50                  | 78%                    | 64,8%–87,2%               |
| **Chênh lệch**                  |                        | **+66 điểm phần trăm** |                           |

Bằng chứng: [`evidence/selected.csv`](evidence/selected.csv), [`artifacts/verification.csv`](artifacts/verification.csv), [`artifacts/results.json`](artifacts/results.json), [`artifacts/selection_locked.csv`](artifacts/selection_locked.csv).

**Bước xem ảnh.** Hai thành viên xem 97 ảnh không có thông tin method, rank, score: 10 ảnh chung, phần còn lại chia đôi. Ảnh chỉ được tính khi nhãn COCO báo có lỗi **và** người xem trả lời `yes`.

- 10 ảnh chung: đồng ý **7/10**. Ba ảnh lệch (`review-001`, `008`, `010`) được chốt theo câu trả lời của Quân, Huy chấp nhận mà không cùng xem lại (`artifacts/review_resolution.csv`). Chỉ `review-001` ảnh hưởng kết quả: ảnh thuộc đối chứng, nếu chọn ngược lại thì đối chứng là 5/50.
- Huy trả lời `yes` ở 13 ảnh không có hộp lỗi (Quân 1 ảnh). Các ảnh này không được tính vì nhãn không báo lỗi. Đây là dấu hiệu câu hỏi xem ảnh được hiểu chưa thống nhất.
- Người xem loại 4 ảnh đề xuất mà nhãn báo có lỗi (3 ảnh do Huy, 1 ảnh do Quân). Nếu chỉ tính theo nhãn: đối chứng 6/50, đề xuất 43/50.
- Việc chốt ba ảnh lệch và giữ nguyên câu trả lời đều được quyết trước khi tính kết quả theo method. Cách chốt `review-001` và việc loại 4 ảnh đề xuất đều làm chênh lệch **nhỏ đi**, không lớn hơn.

**Giới hạn.**

- Một seed ngẫu nhiên và K = 50 nên kết quả còn dao động.
- Chỉ dùng 1.000/5.000 ảnh val2017. COCO không có mã cảnh nên chỉ kiểm được ảnh gần trùng (0 cụm).
- Người thấp dưới 32 px có thể do bị che hoặc cắt mép, không hẳn ở xa.
- Model phụ cùng họ với `yolo26n`, có thể bỏ sót giống nhau. Cách đề xuất tốn thêm một lượt suy luận: 0,164 s/ảnh so với 0,030 s/ảnh của `yolo26n` trên CPU.
- **Sự cố:** 16:47–16:53 ngày 30/11, ảnh gốc, weights và tệp nhãn COCO (có nhãn pool) bị đẩy nhầm lên GitHub, rồi được gỡ khỏi lịch sử bằng force push. Việc này xảy ra trước khi khóa danh sách. Các script chấm điểm và chọn ảnh không đọc nhãn pool. Commit cũ có thể còn xem được qua SHA một thời gian.

### Phân tích lỗi và bước tiếp theo

**Ca sai cụ thể: `coco-000000423617` (proposed rank 45).** Ảnh có điểm `sum=1,300492`, gồm 5 hộp nhỏ của helper không trùng dự đoán M0 đủ tin cậy và 3 hộp nhỏ M0 có conf trong [0,05; 0,30). Ghép với GT cho 4 hộp người cao 21,00–25,09 px chưa được bắt đúng. Tuy nhiên, dòng `review-033` có `confirm=no`, vì vậy kết quả cuối là `verified=false`.

Quan sát ảnh cho thấy các hộp đỏ nằm ở cabin hoặc sau kính xe, nơi chi tiết nhỏ và khó phân biệt. Đây là quan sát để định hướng kiểm tra tiếp; phiếu review không ghi nguyên nhân, nên nhóm **không kết luận GT sai** hoặc người xem sai. Bài học trực tiếp là điểm bất đồng và cờ lỗi theo GT chưa đủ để bảo đảm một ảnh có lỗi được con người xác nhận.

Với công thức `sum`, nhiều hộp ứng viên có thể cộng thành điểm cao; các hộp có thể trùng một người giữa hai nguồn hoặc là dự đoán giả. Đây là cơ chế có thể làm sai thứ tự ưu tiên, chưa phải kết luận đã được chứng minh cho toàn bộ 11 ca proposed không đạt. Thí nghiệm tiếp theo nên kiểm gộp ứng viên theo IoU hoặc giới hạn đóng góp của mỗi vùng, so sánh trên dev rồi đánh giá trên một pool mới; không thay công thức hay danh sách đã khóa của lần chạy này.

**Các điểm cần đọc cùng kết quả:**

- Proposed có 39/50 ảnh đạt và 11/50 ảnh không đạt; baseline có 6/50. Tỷ lệ 78% là tỷ lệ ảnh có lỗi mục tiêu trong danh sách chọn, không phải recall hay độ chính xác tổng thể của detector. Số liệu lấy từ [results.json](artifacts/results.json).
- Có hai ca proposed `coco-000000151480` và `coco-000000433103` mang `confirm=yes` nhưng `gt_has_failure=false`, nên vẫn được tính `false`. Phiếu không ghi nguyên nhân; không đủ căn cứ quy các ca này cho nhãn thiếu. Người không có nhãn, nếu được ghi `unlabeled_person`, chỉ là ghi chú và không tự tạo một ca lỗi đạt protocol.
- Hai người đồng ý ban đầu 7/10 ảnh xem chung. [Ba ca bất đồng](artifacts/review_resolution.csv) được chốt bằng việc Huy chấp nhận câu trả lời của Quân. Đây là quy trình phân xử đã ghi nhận, không phải một lượt xác minh độc lập thứ ba. Lần sau nên yêu cầu lý do cụ thể cho bất đồng hoặc thêm người phân xử độc lập.
- Chỉ dùng 1.000/5.000 ảnh val2017 cho dev và pool, một seed baseline và K=50; không suy rộng chênh lệch +66 điểm phần trăm cho mọi kho ảnh. Cần nhiều seed, một pool mới và ước lượng độ biến động để kiểm chứng độ ổn định.
- pHash chỉ giúp phát hiện gần trùng; chưa có tách cảnh thực sự. Người có hộp cao dưới 32 px cũng có thể do che khuất hoặc cắt mép ảnh, không chỉ do ở xa. Hai model cùng họ có thể bỏ sót giống nhau; việc benchmark có từng được dùng khi phát triển model cũng chưa được nhóm xác minh độc lập.

### Demo và đóng góp

| Thành viên     | Việc đã làm                                                                                                                                                             |
| -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Dương Mạnh Huy | Cấu hình thử nghiệm, tải dữ liệu, suy luận, chấm điểm và chọn công thức, khóa danh sách, xem mù 54 ảnh, kiểm tra bài nộp, README các mục Vấn đề, Cài đặt, Kết quả, Demo |
| Phạm Minh Quân | Chia tập và kiểm ảnh gần trùng, ghép hộp và test, manifest và quyền sử dụng, công cụ xem mù, xem mù 53 ảnh, hình minh họa, README các mục Dữ liệu và Phân tích lỗi      |

**Sử dụng AI.** Huy dùng Claude viết các script của mình, kiểm tra chéo. Câu trả lời xem mù của Huy do Huy tự đưa ra. Phía Quân có dùng Codex để kiểm metadata quyền sử dụng ([ghi chú C08](artifacts/rights_review_notes.txt)).

**Bước demo.** Chạy lại `select_images.py --check`, mở tag `selection-locked` để chỉ ra danh sách có trước kết quả.

**Giải thích một ca sai.** `coco-000000151480` (proposed, rank 13, điểm 3,62) không có lỗi theo nhãn. Ảnh chụp sân bóng chày, hàng khán giả trên khán đài cao khoảng 21–32 px. `yolo26s` @1280 đưa ra 23 hộp nhỏ mà `yolo26n` không có, đa số conf 0,05–0,25, nên tổng conf cao. Nhãn COCO của ảnh có 11 người, không ai cao từ 8 đến dưới 32 px, và không có vùng `iscrowd`. Khi xem lại ảnh và nhãn sau khi có kết quả, nhóm thấy nhiều khán giả không có hộp nhãn riêng. Đây là quan sát sau, chưa phải gán nhãn lại, và không làm thay đổi kết quả: ảnh vẫn tính là `false`. Trong 11 ảnh đề xuất không được xác minh, 7 ảnh không có người nhỏ nào trong nhãn. Cách kiểm chứng tiếp: gán nhãn lại đầy đủ người nhỏ cho các ảnh này rồi tính lại, và thử giới hạn số ứng viên mỗi ảnh để đám đông không lấn át điểm.
