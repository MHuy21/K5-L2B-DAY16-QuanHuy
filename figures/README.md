# Ghi công ảnh minh họa C12

Ba ảnh bên dưới được kiểm trực tiếp trên trang Flickr gốc ngày **2026-12-01**. Cả JSON-LD `ImageObject.license` và liên kết license hiển thị trên trang đều ghi **CC BY 2.0**. Dữ liệu kiểm nguồn rút gọn ở [source_checks.json](source_checks.json); thông tin ghi công dạng bảng ở [credits.csv](credits.csv).

| Tệp / sample_id | Tác giả | Nguồn gốc | Giấy phép |
| --- | --- | --- | --- |
| [coco-000000210273.jpg](coco-000000210273.jpg) | [toehk](https://www.flickr.com/photos/toehk/) | [Flickr 5336041838](https://www.flickr.com/photos/toehk/5336041838/) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| [coco-000000433515.jpg](coco-000000433515.jpg) | [Chris Osborne](https://www.flickr.com/photos/45809285@N00/) | [Flickr 4510111045](https://www.flickr.com/photos/45809285@N00/4510111045/) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| [coco-000000423617.jpg](coco-000000423617.jpg) | [SgTransport](https://www.flickr.com/photos/sgtransport/) | [Flickr 8195678412](https://www.flickr.com/photos/sgtransport/8195678412/) | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |

**Thay đổi áp dụng cho cả ba ảnh:** đã vẽ thêm hộp GT ứng viên bỏ sót màu đỏ và dự đoán M0 màu xanh, sau đó mã hóa lại JPEG. Giữ toàn khung và kích thước ảnh trong bản COCO dùng cho lab; không cắt hoặc phóng to khuôn mặt. Chỉ sao chép đúng các ảnh đã dùng trong bộ review cục bộ, không thay đổi câu trả lời của người xem.

Ảnh sửa đổi được chia sẻ theo CC BY 2.0 của ảnh gốc; việc ghi công không hàm ý tác giả bảo trợ hoặc đồng ý với kết luận của lab. Các hộp bắt nguồn từ annotations COCO, được [COCO Consortium công bố dưới CC BY 4.0](https://cocodataset.org/dataset/termsofuse.htm); phần chú giải hộp được ghi công cho COCO Consortium theo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Tên tác giả ảnh thứ nhất được ghi bằng tài khoản công khai `toehk` vì trường tên hiển thị trên trang có ký tự thay thế; không suy đoán chính tả tên thật. Tên tác phẩm gốc và URL tác giả được giữ trong `source_checks.json`.

Hai ảnh đầu có `verified=true`, ảnh thứ ba có `verified=false` theo [bằng chứng xác minh](../artifacts/verification.csv). Kết luận ở mức ảnh chỉ đòi hỏi ít nhất một người nhỏ bị sót được xác nhận; không thể diễn giải thành mọi hộp đỏ đều đã được xác nhận riêng.
