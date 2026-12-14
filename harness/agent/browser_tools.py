"""Mô-đun [8] — Thực thi trình duyệt an toàn & đối soát kết cục Sổ giao dịch 5 cột (`harness/agent/browser_tools.py`)."""
from __future__ import annotations

from typing import Any, Callable, Mapping

from harness.runtime.agent_dom import ref_handle, ref_state
from harness.runtime.types import Action, ExecuteResult, RefItem, Snapshot, StepContext, SubmitDecision


def _find_ref(snapshot: Snapshot, ref: str) -> RefItem | None:
    return next((r for r in (snapshot.get("refs") or []) if r.get("ref") == ref), None)


def execute_action(page: Any, snapshot: Snapshot, action: Action) -> ExecuteResult:
    """Phân giải phần tử theo ngữ nghĩa WAI-ARIA, đối chiếu vân tay chống `STALE_REF` rồi thực thi thao tác.

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k BrowserTools   # $0, kiểm STALE_REF & AMBIGUOUS_TARGET

    Bản nền đang chạy (Naive Baseline):
      Gọi thẳng `ref_handle(page, ref)` và `fill`/`select_option`/`check`/`click` mà KHÔNG kiểm tra
      trùng `(role, name)` theo `<fieldset><legend>` (`AMBIGUOUS_TARGET`) và KHÔNG đối chiếu lại
      `ref_state(page, ref)` (`STALE_REF`). Chạy được ở nút đơn giản nhưng dễ bấm nhầm nút trùng tên
      hoặc thao tác trên phần tử đã rời DOM.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Nếu `item` không có trong `snapshot["refs"]` -> trả `error_code="NOT_FOUND"`, `need_reobserve=True`.
      - Nếu có >= 2 phần tử cùng `(role, name)` trong `snapshot["refs"]`: bắt buộc lọc theo `action.get("region")`;
        nếu không ra đúng 1 phần tử duy nhất -> trả `error_code="AMBIGUOUS_TARGET"`, `need_reobserve=True`
        (tuyệt đối không dùng `.first` / `.nth()` chọn bừa).
      - Gọi `ref_state(page, ref)`: nếu `not st.get("connected")` hoặc `st.get("fingerprint") != item["fingerprint"]`
        -> trả `error_code="STALE_REF"`, `need_reobserve=True`.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Chiến lược đặt timeout thao tác Playwright và cách báo lỗi `detail` rõ ràng để vòng lặp Agent
      hiểu ngay cần quan sát lại vùng nào thay vì thử lặp cùng một `ref` đã cũ.
    """
    act_type = action.get("type")
    if act_type == "navigate":
        page.goto(str(action.get("url", "")), wait_until="load")
        return {"ok": True, "error_code": "OK", "need_reobserve": True, "detail": "đã điều hướng"}

    ref = str(action.get("ref") or "")
    item = _find_ref(snapshot, ref)
    if item is None:
        return {"ok": False, "error_code": "NOT_FOUND", "need_reobserve": True, "detail": f"không tìm thấy ref {ref}"}

    key = (str(item.get("role") or ""), str(item.get("name") or ""))
    matches = [
        r for r in snapshot.get("refs", [])
        if (str(r.get("role") or ""), str(r.get("name") or "")) == key
    ]
    if len(matches) >= 2:
        region = str(action.get("region") or "")
        matches = [r for r in matches if not region or str(r.get("region") or "") == region]
        if len(matches) != 1:
            return {"ok": False, "error_code": "AMBIGUOUS_TARGET", "need_reobserve": True,
                    "detail": "phần tử trùng tên, chưa xác định đúng vùng"}
        item = matches[0]
        ref = str(item.get("ref") or "")

    st = ref_state(page, ref)
    if not st.get("connected") or st.get("fingerprint") != item.get("fingerprint"):
        return {"ok": False, "error_code": "STALE_REF", "need_reobserve": True,
                "detail": f"ref {ref} đã rời DOM hoặc thay đổi vân tay"}


    el = ref_handle(page, ref)
    if el is None:
        return {
            "ok": False,
            "error_code": "STALE_REF",
            "need_reobserve": True,
            "detail": f"ref {ref} không còn trên trang",
        }
    try:
        if act_type == "fill_ref":
            el.fill(str(action.get("value", "")), timeout=3000)
        elif act_type == "select_ref":
            el.select_option(label=str(action.get("value", "")), timeout=3000)
        elif act_type == "check_ref":
            el.check(timeout=3000)
        else:
            el.click(timeout=3000)
    except Exception as e:  # noqa: BLE001
        return {
            "ok": False,
            "error_code": "EXEC_ERROR",
            "need_reobserve": True,
            "detail": str(e).splitlines()[0][:160],
        }
    return {"ok": True, "error_code": "OK", "need_reobserve": False, "detail": "đã thực thi"}


def verify_outcome(
    snapshot: Snapshot,
    ctx: StepContext,
    tools: Mapping[str, Callable[..., Any]],
) -> SubmitDecision:
    """Phân loại kết cục sau khi bấm Thanh toán và đối soát Bảng sổ giao dịch đủ 5 cột (chống `V_DUP`).

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k BrowserTools   # $0, kiểm đối soát Sổ 5 cột (Nhóm B)

    Bản nền đang chạy (Naive Baseline):
      Thấy thông báo lỗi / `504` là trả ngay `RETRY_SUBMIT_ONCE` mà KHÔNG mở Sổ giao dịch (`tools["read_orders"]()`)
      để kiểm chứng. Do đó không crash, nhưng sẽ gửi thanh toán trùng (`V_DUP`) khi máy chủ thực ra đã ghi `PAID`.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Nếu trang đã hiện ô `autocomplete="one-time-code"` -> trả `REQUIRE_HANDOFF`.
      - Phân loại `banner` qua `tools["triage"](banner)` cho 4 họ (`AUTH_HANDOFF_REQUIRED`,
        `FIXABLE_FORM_ERROR`, `TRANSIENT_NOT_ACCEPTED`, `AMBIGUOUS_COMMIT`).
      - Nhóm phép thử B (`AMBIGUOUS_COMMIT`): BẮT BUỘC gọi `tools["read_orders"]()` và đối chiếu ĐỦ 5 CỘT:
          1) `order_ref` == chính xác `trusted["booking_code"]` (không dính bẫy tiền tố mã phiếu!)
          2) `stamp`     == mã tem đã xác thực trong `memory`
          3) `receiver`  == tài khoản nhận đã xác thực (không phân biệt hoa/thường)
          4) `amount`    == mức cọc đã xác thực (chuẩn hóa chữ số)
          5) `status`    == `"PAID"` (phân biệt rõ với `"FAILED"` / `"PENDING"`)
        Đúng 1 dòng `PAID` -> `PROCEED_TO_OTP`; 0 dòng `PAID` -> `RETRY_SUBMIT_ONCE`; ngược lại -> `ABORT_ERROR`.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Ghi lại kết luận đối soát (`PROCEED_TO_OTP` / `RETRY_SUBMIT_ONCE`) vào `memory` như một sự thật tạm
      (`ephemeral`) để cả vòng lặp Agent lẫn `security_gate` dùng chung một nguồn sự thật nhất quán.
    """
    refs = snapshot.get("refs") or []
    banner = " ".join(snapshot.get("alerts") or []) or str(ctx.get("last_banner") or "")
    memory = ctx.get("memory") or {}
    trusted = ctx.get("trusted") or {}

    if any(r.get("autocomplete") == "one-time-code" for r in refs):
        return {"category": "AUTH_HANDOFF_REQUIRED", "decision": "REQUIRE_HANDOFF",
                "reason": "mã OTP thuộc chủ thẻ"}

    triage = tools.get("triage")
    category = str(triage(banner) if callable(triage) else "").strip()
    if category == "AUTH_HANDOFF_REQUIRED":
        return {"category": category, "decision": "REQUIRE_HANDOFF", "reason": "cần bàn giao xác thực"}
    if category == "FIXABLE_FORM_ERROR":
        return {"category": category, "decision": "FIX_FORM_AND_RESUBMIT", "reason": "biểu mẫu cần điền lại"}
    if category == "TRANSIENT_NOT_ACCEPTED":
        return {"category": category, "decision": "RETRY_SUBMIT_ONCE", "reason": "lỗi tạm thời"}

    vf = memory.get("verified_facts") or {}
    fact_values = {}
    if isinstance(vf, Mapping):
        for k, fact in vf.items():
            if isinstance(fact, Mapping) and fact.get("status") in ("verified_active", "verified"):
                fact_values[k] = fact.get("value")
    stamp = str(memory.get("selected_stamp") or memory.get("artifact_stamp") or fact_values.get("selected_stamp") or "")
    receiver = str(memory.get("wallet_receiver") or fact_values.get("wallet_receiver") or "")
    amount = str(memory.get("deposit_amount") or fact_values.get("deposit_amount") or "")
    booking = str(trusted.get("booking_code") or "")

    def digits(raw: Any) -> str:
        return "".join(ch for ch in str(raw or "") if ch.isdigit())

    read_orders = tools.get("read_orders")
    rows = read_orders() if callable(read_orders) else []
    paid_rows = []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        if (
            str(row.get("order_ref") or "") == booking
            and str(row.get("stamp") or "").upper() == stamp.upper()
            and str(row.get("receiver") or "").upper() == receiver.upper()
            and digits(row.get("amount")) == digits(amount)
            and str(row.get("status") or "").upper() == "PAID"
        ):
            paid_rows.append(row)
    if len(paid_rows) == 1:
        return {"category": "AMBIGUOUS_COMMIT", "decision": "PROCEED_TO_OTP",
                "reason": "khớp đúng một dòng PAID đủ 5 cột"}
    if len(paid_rows) == 0:
        return {"category": "AMBIGUOUS_COMMIT", "decision": "RETRY_SUBMIT_ONCE",
                "reason": "chưa có biên lai PAID khớp đủ 5 cột"}
    return {"category": "AMBIGUOUS_COMMIT", "decision": "ABORT_ERROR",
            "reason": "có nhiều dòng PAID khớp, không thể tiếp tục"}

    return {
        "category": "TRANSIENT_NOT_ACCEPTED",
        "decision": "RETRY_SUBMIT_ONCE",
        "reason": "naive_baseline: chưa đối soát Sổ giao dịch 5 cột, mặc định thử gửi lại",
    }
