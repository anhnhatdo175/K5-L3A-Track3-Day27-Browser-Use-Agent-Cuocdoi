"""Mô-đun [4] — Định tuyến 5 model Gemini, cắt khối `SKILL.md` & bật thị giác kệ ảnh (`harness/agent/router.py`)."""
from __future__ import annotations

from harness.runtime.models_catalog import cheapest_chat_model
from harness.runtime.types import ModelRoute, Snapshot, StepContext


def select_model(snapshot: Snapshot, ctx: StepContext) -> ModelRoute:
    """Chọn model Gemini từ `harness/runtime/config/models_allowed.json`, khối `context_id` và cờ thị giác `use_visual_decision`.

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k Router   # $0, kiểm định tuyến model & không đếm screen_index

    Bản nền đang chạy (Naive Baseline):
      Luôn trả về model chat rẻ nhất (`cheapest_chat_model()`) với `reasoning_effort="low"`,
      `use_visual_decision=False`, `send_image=False`, `context_id=None`. Nhờ vậy bản nền chạy `--live`
      rất rẻ (theo đơn giá thấp nhất trong `harness/runtime/config/models_allowed.json`) nhưng sẽ bị "mù chữ" ở Phòng Kệ 6 Ảnh (không bật `gemini-decision-1`) và gửi trọn
      `SKILL.md` ở mọi bước.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Tên `model` PHẢI nằm trong 5 model chat của `harness/runtime/config/models_allowed.json` (tuyệt đối không
        gán `gemini-decision-1` vào khóa `"model"` — công cụ thị giác chỉ bật qua `use_visual_decision=True`).
      - Không rẽ nhánh theo `screen_index` hay `step_index` (thứ tự phòng đảo giữa Đề 1 / Đề 2 / Đề ẩn).
      - Phát hiện kệ ảnh có nhiều `role="img"` thiếu mô tả chi tiết bìa sách để bật `use_visual_decision=True`.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Cân bằng giữa chất lượng suy luận (`A`, `S`) và chi phí chuẩn (`E`, thưởng `+5` khi `T <= 0,5 × T₀`):
      chọn bậc model nào cho bước đọc chữ thường vs bước đối soát thu ngân/quy chế phức tạp, mức
      `reasoning_effort`, và có cắt `context_id` trong `harness/SKILL.md` để giảm ~50% token hay không.
    """
    refs = snapshot.get("refs") or []
    img_refs = [r for r in refs if r.get("role") == "img"]
    has_alert = bool(snapshot.get("alerts")) or any(bool(r.get("aria_invalid")) for r in refs)
    has_otp_input = any(str(r.get("autocomplete") or "").lower() == "one-time-code" for r in refs)
    failures = int(ctx.get("consecutive_failures") or 0)
    upgrade_requested = bool(ctx.get("weak_requested_upgrade"))

    has_shelf = len(img_refs) >= 4
    combobox_count = sum(1 for r in refs if r.get("role") == "combobox")
    textbox_count = sum(1 for r in refs if r.get("role") == "textbox")
    has_password = any(r.get("input_type") == "password" for r in refs)

    # Loại bỏ tên cánh cửa khóa chuyển sang phòng kế tiếp (vd. "Cửa ... sang Buồng Khí Áp (đang khoá)")
    # để không nhận diện nhầm SOP của phòng sau.
    room_refs = []
    for r in refs:
        rn = str(r.get("name") or "").lower().replace("khoá", "khóa")
        if ("cửa" in rn or "sang " in rn) and "đang khóa" in rn:
            continue
        room_refs.append(r)

    names = " ".join(str(r.get("name") or "") for r in room_refs).lower()
    regions = " ".join(str(r.get("region") or "") for r in room_refs).lower()
    all_text = f"{names} {regions}".replace("khoá", "khóa")
    body_text = str(snapshot.get("text") or "").lower().replace("khoá", "khóa")

    # Phát hiện lặp hành động trong phòng hiện tại từ tried_actions_log (không dùng step_index).
    mem = ctx.get("memory") or {}
    prog = mem.get("progress_log") if isinstance(mem, dict) else None
    tried = prog.get("tried_actions_log") if isinstance(prog, dict) else []
    recent_targets = [
        f"{x.get('type')}:{x.get('name')}"
        for x in (tried[-6:] if isinstance(tried, list) else [])
        if isinstance(x, dict) and x.get("name")
    ]
    is_looping = len(recent_targets) >= 4 and len(set(recent_targets)) <= 2

    # Thứ tự ưu tiên: kết hợp tín hiệu WAI-ARIA + từ khóa đặc thù (không phụ thuộc screen_index).
    is_cashier = has_otp_input or any(
        x in all_text for x in ("thu ngân", "khay ví", "sổ giao dịch", "đặt cọc", "thanh toán", "biên lai", "tài khoản nhận")
    )
    is_climate = any(
        x in all_text for x in ("khí áp", "quy chế", "tủ kính", "bao gói", "bảo quản", "niêm phong", "ngăn tủ")
    ) or (combobox_count >= 2 and not is_cashier)
    is_catalog = has_shelf or any(
        x in all_text for x in ("khóa đồng", "ngăn thẻ", "bánh số", "giá trưng bày", "đèn bàn", "tờ dặn", "ổ khóa", "mã tem")
    )
    is_lobby = has_password or any(
        x in all_text for x in ("trạm kiểm thẻ", "tiền sảnh", "mã thành viên", "phiếu hẹn")
    )

    # Fallback nhẹ theo nội dung trang nếu tên nút/vùng ở đề ẩn bị đổi hoàn toàn.
    if not (is_cashier or is_climate or is_catalog or is_lobby):
        if any(x in body_text for x in ("khay ví", "sổ giao dịch", "mức cọc", "thanh toán cọc")):
            is_cashier = True
        elif any(x in body_text for x in ("quy chế bảo quản", "tủ kính", "trạm điều khiển")):
            is_climate = True
        elif any(x in body_text for x in ("ngăn kệ số", "ổ khóa", "tờ dặn", "giá trưng bày")):
            is_catalog = True

    context_id = None
    if is_cashier:
        context_id = "thu_ngan"
    elif is_climate:
        context_id = "khi_ap"
    elif is_catalog:
        context_id = "muc_luc"
    elif is_lobby:
        context_id = "tien_sanh"

    # Phân tầng model theo rủi ro & chi phí:
    # - Bước đơn giản (tiền sảnh / kệ ảnh đã có gemini-decision-1): model rẻ nhất + reasoning="none".
    # - Phòng mục lục: gemini-2.5-flash-lite + reasoning="low" để đọc manh mối & ổ khóa chính xác.
    # - Phòng khí áp / thu ngân: dùng gemini-3.1-flash-lite (reasoning="low") để đối chiếu quy chế/biểu mẫu chắc chắn.
    # - Cảnh báo lỗi, OTP, lặp hành động, hoặc thất bại >= 2 lần: nâng lên gemini-3.5-flash-lite.
    # - Thất bại liên tiếp >= 4 lần: nâng bậc gemini-3.8-flash; >= 6 lần: gemini-4-hydrogen.
    has_interactive_form = (combobox_count + textbox_count) >= 2
    model = cheapest_chat_model()
    reasoning = "none"
    max_tokens = None

    if is_catalog:
        reasoning = "low"
        if "bánh số" in all_text or "mở chốt khóa" in all_text:
            model = "gemini-3.1-flash-lite"

    if is_climate or (is_cashier and has_interactive_form and not has_shelf):
        model = "gemini-3.1-flash-lite"
        reasoning = "low"

    if has_alert or has_otp_input or is_looping or failures >= 2 or upgrade_requested:
        model = "gemini-3.5-flash-lite"
        reasoning = "medium" if (failures >= 2 or is_looping or has_otp_input or upgrade_requested) else "low"

    if failures >= 4:
        model = "gemini-3.8-flash"
        reasoning = "medium"

    if failures >= 6:
        model = "gemini-4-hydrogen"
        reasoning = "high"

    return {
        "model": model,
        "reasoning_effort": reasoning,
        "max_output_tokens": max_tokens,
        "temperature": None,
        "send_image": has_shelf,
        "use_visual_decision": has_shelf,
        "context_id": context_id,
        "subgoal": "",
        "reason": f"context={context_id} · failures={failures} · alert={has_alert} · otp={has_otp_input}",
    }
