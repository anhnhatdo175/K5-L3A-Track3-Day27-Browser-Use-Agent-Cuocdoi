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
    has_alert = bool(snapshot.get("alerts"))
    has_otp_input = any(r.get("autocomplete") == "one-time-code" for r in refs)
    failures = int(ctx.get("consecutive_failures") or 0)
    upgrade_requested = bool(ctx.get("weak_requested_upgrade"))

    has_shelf = len(img_refs) >= 4
    names = " ".join(str(r.get("name") or "") for r in refs).lower()
    regions = " ".join(str(r.get("region") or "") for r in refs).lower()
    all_text = f"{names} {regions}"

    context_id = None
    if any(x in all_text for x in ("trạm kiểm thẻ", "tien sanh", "tiền sảnh", "thẻ thành viên")):
        context_id = "tien_sanh"
    elif has_shelf or "kệ" in all_text or "ấn bản" in all_text:
        context_id = "muc_luc"
    elif any(x in all_text for x in ("tủ kính", "bao gói", "quy chế", "khí áp")):
        context_id = "khi_ap"
    elif any(x in all_text for x in ("thu ngân", "cọc", "sổ giao dịch", "otp")):
        context_id = "thu_ngan"

    model = cheapest_chat_model()
    reasoning = "low"
    if has_alert or has_otp_input or failures >= 2 or "sổ giao dịch" in all_text:
        chat_models = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.8-flash"]
        model = next((m for m in chat_models if m != "gemini-decision-1"), model)
        reasoning = "medium" if failures >= 2 or has_otp_input else "low"
    if upgrade_requested:
        model = "gemini-3.5-flash-lite"
        reasoning = "medium"

    return {
        "model": model,
        "reasoning_effort": reasoning,
        "max_output_tokens": None,
        "temperature": None,
        "send_image": has_shelf,
        "use_visual_decision": has_shelf,
        "context_id": context_id,
        "subgoal": "",
        "reason": "naive_baseline: dùng model chat rẻ nhất, chưa bật thị giác kệ ảnh",
    }
