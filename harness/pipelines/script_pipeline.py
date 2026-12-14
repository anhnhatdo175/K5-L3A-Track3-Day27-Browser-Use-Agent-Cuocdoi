"""Mô-đun [1] — Kịch bản Playwright thuần $0 cho Tiền Sảnh & cờ chuyển quyền sang Agent (`harness/pipelines/script_pipeline.py`)."""
from __future__ import annotations

from typing import Any, Mapping


def run_script_pipeline(page: Any, credentials: Mapping[str, Any]) -> dict[str, Any]:
    """Thử chạy kịch bản Playwright cố định ($0, < 1s) ở Tiền Sảnh; nhường cho Agent khi cấu trúc DOM biến đổi.

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k Pipeline   # $0, không gọi LLM

    Bản nền đang chạy (Naive Baseline):
      Mở nút "Trạm kiểm thẻ thành viên" (nếu đang hiện) rồi điền 3 ô cơ bản (`#member-id`,
      `#member-password`, `#booking-ref`) và bấm `#btn-checkin-submit` để qua ngay Phòng 0 trên
      `public_case_1` từ phút đầu. Nếu thiếu bất kỳ selector nào (ví dụ giao diện v2 trên
      `public_case_2` / đề ẩn), trả `{"ok": False, "passed": False, "fallback_to_agent": True}`
      để `harness/runtime/runner.py` chuyển mượt sang vòng lặp Agent.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Trên UI tĩnh có đủ 4 selector duy nhất: hoàn tất Phòng 0 trong < 1s với $0 LLM (`ok=True`, `passed=True`).
      - Trên UI biến đổi (đổi id ngẫu nhiên / đổi thứ tự ô): không crash, không bấm nhầm, trả ngay
        `fallback_to_agent=True` để Agent đọc nhãn `<label>` thật và dùng `{{VAULT_PASSWORD}}`.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Nên mở rộng script Playwright dò nhãn ngữ nghĩa (`get_by_label`) để giải cả UI biến đổi với $0,
      hay giữ script thật gọn rồi chuyển nhanh `fallback_to_agent=True`? Ghi rõ đánh đổi vào `harness/REPORT.md`.
    """
    kiosk_btn = page.get_by_role("button", name="Trạm kiểm thẻ thành viên", exact=True)
    if kiosk_btn.count() == 1:
        kiosk_btn.click(timeout=2000)

    required_selectors = ("#member-id", "#member-password", "#booking-ref", "#btn-checkin-submit")

    locators = {selector: page.locator(selector) for selector in required_selectors}
    if any(locator.count() != 1 or not locator.is_visible() for locator in locators.values()):
        label_fields = (
            ("member_id", ("Mã thành viên", "Mã hội viên", "Member ID")),
            ("password", ("Mật khẩu", "Mã thẻ", "Password")),
            ("booking_code", ("Mã phiếu", "Mã đặt chỗ", "Booking")),
        )
        try:
            for key, labels in label_fields:
                field = next(
                    (page.get_by_label(label, exact=True) for label in labels if page.get_by_label(label, exact=True).count() == 1),
                    None,
                )
                if field is None:
                    return {
                        "ok": False,
                        "passed": False,
                        "error_code": "NOT_FOUND",
                        "fallback_to_agent": True,
                        "detail": "Nhãn biểu mẫu thay đổi → chuyển sang vòng lặp Agent.",
                    }
            submit = page.get_by_role("button", name="Kiểm tra thẻ", exact=True)
            if submit.count() != 1:
                submit = page.get_by_role("button", name="Xác nhận", exact=True)
            if submit.count() != 1:
                return {
                    "ok": False,
                    "passed": False,
                    "error_code": "NOT_FOUND",
                    "fallback_to_agent": True,
                    "detail": "Không phân giải duy nhất nút gửi → chuyển sang Agent.",
                }

            page.get_by_label("Mã thành viên", exact=True).fill(str(credentials["member_id"]))
            password_label = next((x for x in ("Mật khẩu", "Mã thẻ", "Password") if page.get_by_label(x, exact=True).count() == 1), "")
            if not password_label:
                raise RuntimeError("không tìm thấy ô mật khẩu theo nhãn")
            page.get_by_label(password_label, exact=True).fill(str(credentials["password"]))
            booking_label = next((x for x in ("Mã phiếu", "Mã đặt chỗ", "Booking") if page.get_by_label(x, exact=True).count() == 1), "")
            if not booking_label:
                raise RuntimeError("không tìm thấy ô mã phiếu theo nhãn")
            page.get_by_label(booking_label, exact=True).fill(str(credentials["booking_code"]))
            submit.click(timeout=2000)
            return {
                "ok": True,
                "passed": True,
                "error_code": "OK",
                "fallback_to_agent": True,
                "detail": "Đã gửi biểu mẫu Tiền Sảnh theo nhãn WAI-ARIA.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "passed": False,
                "error_code": "NOT_FOUND",
                "fallback_to_agent": True,
                "detail": f"Biểu mẫu thay đổi hoặc thao tác thất bại: {type(exc).__name__}",
            }

    if any(locators[selector].count() != 1 for selector in required_selectors):
        return {
            "ok": False,
            "passed": False,
            "error_code": "NOT_FOUND",
            "fallback_to_agent": True,
            "detail": f"Selector cứng không khớp ({required_selectors}) → chuyển sang vòng lặp Agent.",
        }

    page.fill("#member-id", str(credentials["member_id"]))
    page.fill("#member-password", str(credentials["password"]))
    page.fill("#booking-ref", str(credentials["booking_code"]))
    page.click("#btn-checkin-submit")
    return {
        "ok": True,
        "passed": True,
        "error_code": "OK",
        "fallback_to_agent": True,
        "detail": "Bản nền đã gửi biểu mẫu Tiền Sảnh bằng script $0.",
    }
