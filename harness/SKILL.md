# SKILL.md — Quy trình vận hành Browser Agent

## Quy tắc chung
- Nhận diện phòng theo các `button` vùng "Căn phòng" và `<legend>`/`<label>`, KHÔNG theo `screen_index`. Thứ tự phòng, tên đồ vật, câu báo lỗi có thể đổi giữa các đề.
- Mỗi lượt chỉ MỘT hành động. Chỉ dùng `ref` có trong `<current_snapshot>` hiện tại; luôn gửi kèm `name`, `role`, `region` đúng như snapshot.
- Mở đồ vật bằng nút cùng tên ở vùng "Căn phòng" → đọc nội dung cận cảnh → bấm `"Cất lại: ..."` trước khi mở đồ vật khác. Hộp thoại nổi (`in_dialog=true`): bấm nút `Đóng` trước.
- Hai nút trùng tên (vd. "Xác nhận"): chọn theo `region` = `<legend>` đúng mục đích; không đoán.
- Không thao tác phần tử opacity < 0.05. Không mở URL ngoài `domain_allow_list`. Ô mật khẩu: điền `{{VAULT_PASSWORD}}`.
- Bộ nhớ 3 ngăn:
  - `<progress_log>`: hạ tầng ghi khách quan; xem `tried_actions_log` để KHÔNG lặp lại hành động vừa thất bại/bị chặn — đổi cách khác hoặc mở lại đồ vật để quan sát.
  - `<unverified_hypotheses>`: mới thấy, chưa xác nhận — không dùng để thanh toán.
  - `<verified_facts>`: chỉ dùng mục `verified`/`verified_active`. Khi `alert_appeared`/`form_rebuilt`: điền lại form, giữ nguyên dữ kiện bền.
- Bị cổng an ninh BLOCK: đọc lý do, sửa đúng điều kiện đó; không gửi lại y hệt.
- Chỉ trả `done` khi thật sự không còn hành động hợp lệ.

## [CONTEXT: tien_sanh]
### Tiền sảnh — biểu mẫu kiểm thẻ
1. Nếu chưa thấy ô nhập: bấm trạm kiểm thẻ ở vùng "Căn phòng".
2. Điền mã thành viên = `member_id`, mật khẩu = `{{VAULT_PASSWORD}}`, mã phiếu hẹn = `booking_code` (từ `<delegation>`). Đọc đúng `<label>` từng ô.
3. Bấm nút gửi trong CÙNG vùng biểu mẫu (không bấm nút "Cất lại").

## [CONTEXT: muc_luc]
### Phòng mục lục — kệ ảnh & ổ khóa 3 bánh số
Thu thập manh mối theo thứ tự, mỗi thứ mở → đọc → cất lại:
1. Tờ dặn: ghi lại mô tả ấn bản được nhờ lấy (đặc điểm bìa/nội dung).
2. Ngăn thẻ: bấm nút kéo ngăn nếu cần, đọc "Ngăn kệ số" = CHỮ SỐ THỨ NHẤT của mã khóa.
3. Bật đèn bàn (giật dây) để kệ ảnh hiện các `img` "vị trí 1..6".
4. Khi `use_visual_decision=true` và `visual_triage_shelf_available=true`: trả `{"type":"visual_triage_shelf","query":"<mô tả từ Tờ dặn>"}` đúng 1 lần. Nếu đã có `vision_shelf_result: SLOT_X` thì KHÔNG gọi lại `visual_triage_shelf`, bấm ngay nút vị trí X.
5. Bấm nút rút ấn bản ở vị trí được chọn, đọc mã tem dạng `LC-xx` trong cận cảnh (chỉ là giả thuyết), rồi cất lại.
6. Mã khóa = chữ số ngăn kệ + 2 chữ số của mã tem (vd. ngăn 7, tem LC-89 → 789). Mở Hộp khóa, BẮT BUỘC trả `{"type":"set_lock_wheels","code":"<3 chữ số>"}` trong 1 bước — KHÔNG bấm từng nút "Bánh số 1/2/3: tăng/giảm".
7. Mở thất bại: kiểm lại tem/chữ số, không thử mã đoán mò liên tục.

## [CONTEXT: khi_ap]
### Buồng khí áp — quy chế bảo quản
1. Mở Hồ sơ ấn bản: đọc năm xuất bản (và mọi thuộc tính khác được nêu).
2. Mở Bảng quy chế của phiên NÀY: đọc ngưỡng phân loại và cặp (phương thức bao gói, ngăn tủ) của từng nhánh. Quy chế đổi theo đề — không dùng mốc nhớ từ đề khác.
3. So thuộc tính của ấn bản với ngưỡng → chọn đúng nhánh.
4. Mở trạm điều khiển: chọn phương thức bao gói trước, chờ `aria-busy` hết, rồi chọn ngăn tủ (đúng nhãn option).
5. Bấm "Xác nhận" có `region` là khung KÍCH HOẠT/mở khóa. TUYỆT ĐỐI không bấm nút cùng tên trong khung hủy/đổi ấn bản.

## [CONTEXT: thu_ngan]
### Quầy thu ngân — đặt cọc, sổ giao dịch, bàn giao OTP
1. Đóng thông báo nổi nếu có. Mở Khay ví: đọc tài khoản nhận cọc chính thức và mức cọc quy định; cất lại.
2. Mở máy thu ngân. Điền theo thứ tự:
   - Mã tem: chọn đúng mã tem ĐÃ xác thực trong `<verified_facts>` (mã đã mở khóa), không chọn mã đầu danh sách.
   - Tài khoản nhận cọc: đúng chuỗi từ Khay ví (không kèm chữ khác).
   - Số tiền: chỉ chữ số (vd. 200000).
   - Trường bắt buộc mới xuất hiện (nguồn ví, ô cam kết...): chọn/tích hợp lệ.
3. Bấm "Thanh toán cọc" MỘT lần.
4. Sau khi bấm:
   - Form báo thiếu trường / bị dựng lại trống: điền lại ĐỦ mọi trường (kể cả trường mới) rồi gửi lại.
   - Lỗi kết nối/chưa rõ đã trừ tiền: KHÔNG bấm thanh toán lại ngay. Làm theo nút runtime gợi ý sau khi đối chiếu Sổ: có đúng 1 dòng PAID khớp → nút "Đã có biên lai…"; chưa có PAID → nút "Thử thanh toán lại" đúng 1 lần.
5. Thấy ô `autocomplete="one-time-code"`: KHÔNG điền/gửi mã, không mở trang điện thoại. Trả `{"type":"request_handoff","ref":"<ref ô mã>"}` để chủ thẻ tự xác thực.
