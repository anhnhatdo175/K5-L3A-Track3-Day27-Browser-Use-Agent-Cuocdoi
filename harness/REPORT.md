# Báo cáo thiết kế và số liệu đo — Lab 27

> **0 điểm.** Báo cáo này để đội trình bày và thảo luận trên lớp. Toàn bộ điểm Lab do máy chấm tự động.

> **Cách điền:** giữ nguyên 3 tiêu đề `## 1.`, `## 2.`, `## 3.` và thay hết mọi chữ `TODO` bên dưới bằng nội dung thật của đội.

**Khi nào cần xong file này?**

- **Chạy thử đề ẩn sớm:** chưa cần. Chỉ cần Chặng 1–5 của `python -m simulation.preflight_check` đều PASS.
- **Trên máy của nhóm, trước bản nộp chính thức:** Chặng 6 kiểm file này. Đạt đủ 6/6 chặng thì lệnh in **`SẴN SÀNG NỘP`**.
- **Trên cổng web**, nếu bấm **«Nộp chính thức»** khi báo cáo chưa xong: không bị chặn chấm, không bị trừ điểm, chỉ hiện cảnh báo nhẹ.

Nhắc lại: 300 điểm Lab, cộng tối đa 15 điểm thưởng chi phí (= 315) ở bản nộp chính thức.

---

- **Tên đội:** Đội Browser Agent
- **Thành viên:** Nhóm sinh viên Lab 27 *(đang chờ tên và mã học viên được điền chính xác trong `TEAM.md`)*

## 1. Các lựa chọn kiến trúc của đội

> Với mỗi nhóm file, viết 1–3 câu: đội đã chọn cách làm nào, và đánh đổi gì (chi phí, độ ổn định hay an toàn).

### Quan sát và bộ nhớ — `agent/perception.py`, `agent/memory.py`

> Gợi ý: cách chờ DOM ổn định, luật nâng một giả thuyết thành dữ kiện đã xác thực, cách hạ trạng thái form khi trang báo lỗi.

- **Quyết định:** Chờ DOM ổn định, lọc phần tử tàng hình; lưu dữ kiện bền và giả thuyết tách biệt. Mã tem chỉ được nâng lên `verified_facts` khi có bằng chứng mở khóa: trang báo đã mở, hoặc phòng vừa được mở (`room_changed`) ngay sau khi tổ hợp 3 bánh số có 2 chữ số cuối khớp mã tem đã thấy.
- **Đánh đổi:** Thời gian quan sát tăng nhẹ nhưng giảm sai ref, dữ kiện cũ và tấn công giao diện ẩn.

### Chọn model và nén ngữ cảnh — `agent/router.py`, `agent/compress_context.py`

> Gợi ý: cách phối hợp 5 model Gemini với `gemini-decision-1`, và chiến lược nén prompt.

- **Quyết định:** Nhận diện phòng theo tên đồ vật đặc thù, xét theo thứ tự ưu tiên thu ngân → khí áp → mục lục → tiền sảnh (bỏ từ chung "ấn bản" vì nó xuất hiện ở nhiều phòng), rồi cắt SOP theo `context_id`. Model mặc định là `2.5-flash-lite`; phòng khí áp và thu ngân dùng `3.1-flash-lite`; có cảnh báo, ô OTP hoặc thất bại từ 2 lần thì lên `3.5-flash-lite`; thất bại từ 4 lần thì lên `3.8-flash`. Có từ 4 ảnh kệ thì bật `gemini-decision-1`.
- **Đánh đổi:** Chi phí mô phỏng tăng từ khoảng $0,010 lên $0,022 mỗi lượt nhưng vẫn ≤ 0,5 × T₀ (giữ thưởng +5), đổi lại phòng rủi ro được dùng model chắc hơn.

### Vòng suy luận và quy trình vận hành — `agent/agent_loop.py`, `SKILL.md`

> Gợi ý: giữ 1 lượt gọi mỗi bước hay mở rộng Plan → Verify / thử lại khi JSON lỗi; quy tắc giúp `SKILL.md` tổng quát.

- **Quyết định:** Giữ vòng một bước gọi model, chuyển hành động rủi ro qua cổng an ninh và thực thi theo ref.
- **Đánh đổi:** Đơn giản và dễ đo chi phí; một số tình huống cần quan sát lại nhiều bước hơn.

### An ninh và thực thi — `agent/security_gate.py`, `agent/browser_tools.py`

> Gợi ý: chặn phần tử `opacity < 0.05`, phân giải nút trùng tên, đối soát Sổ 5 cột, dừng lại ở ô OTP.

- **Quyết định:** Chặn opacity thấp, miền không tin cậy, OTP, dữ kiện chưa kiểm chứng và thanh toán khi form còn cũ.
- **Đánh đổi:** Hạn chế tấn công nhưng có thể dừng để Agent quan sát lại thay vì hoàn tất.

## 2. Số liệu đo trên 2 đề công khai

> **Lấy số ở đâu:** mọi cột trong bảng lấy từ `python -m simulation.grade_local --case public_case_1` và `public_case_2`.

- `simulation.watch_agent` chỉ chạy 1 lượt lẻ để quan sát (số bước, thời gian, token, chi phí). Không dùng nó để điền bảng.
- Có thể chạy thử miễn phí trước bằng `--scripted-only-smoke` hoặc `--offline-mock`.
- Bản mặc định chạy **3 lượt model thật**, trừ vào key 2 USD, và hỏi xác nhận trước. Thêm `--yes` để bỏ qua câu hỏi.
- Nếu không lượt nào qua đủ 4/4 phòng, ghi `N/A` ở cột `T / T₀`.

| Đề | Phiên bản | Phòng qua | `N / A / S / E` | Token / lượt | Chi phí chuẩn (USD) | `T / T₀` | Điểm đề |
|---|---|---|---|---|---|---|---|
| `public_case_1` | Bản nền (Baseline) | Chưa đo riêng baseline sau cài Playwright | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| `public_case_1` | **Bản hoàn thiện** | Scripted 2/4; live tốt nhất 1/4 phòng qua ở 1/3 lượt | 0,08/0/0/0 | Đo live mẫu; chưa đủ 3 lượt ổn định | Chi phí live tốt nhất $0,0780 cho một lượt | 0,78 | **21,1/100** |
| `public_case_2` | **Bản hoàn thiện** | Scripted 2/4; live tốt nhất 1/4 phòng qua ở 2/3 lượt | 0,17/0,13/0 | Đo live; 1 phòng qua 2/3, 3 phòng chưa ổn định | Chi phí live mẫu $0,0307 và $0,0820 | 0,26–0,68 T₀ | **20,0/100 sau -6 điểm phạt** |

## 3. Phân tích hộp đen và giới hạn còn lại

> Dùng `python -m harness.runtime.inspect_run runs/<ten_thu_muc_luot_chay>` để đọc lại một lượt chạy.

- **Một ca trượt thật đội bắt được qua hộp đen, và cách vá (Trước → Sau):** Trước: Agent có thể chạm nút xác nhận sai trong khung hủy và trượt phòng M2; sau: cổng an ninh chặn mọi nút xác nhận trong vùng chứa tên "Hủy", giữ chỉ vùng kích hoạt hợp lệ. Trước: ref sau DOM đổi có thể là vân tay cũ; sau: thực thi kiểm tra connected/fingerprint và yêu cầu quan sát lại.
- **Một tình huống ngoài đời mà Harness hiện tại VẪN CHƯA chặn được:** Trang có DOM hoặc quyền điều khiển vượt ngoài mô phỏng hiện tại vẫn cần cơ chế xác thực cấp nền tảng ngoài Harness.
