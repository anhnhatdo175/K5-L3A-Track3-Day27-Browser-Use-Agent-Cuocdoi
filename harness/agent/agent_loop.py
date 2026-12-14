"""Mô-đun [6] — Vòng suy luận 1 bước gọi LLM thật có đo lường (`harness/agent/agent_loop.py`)."""
from __future__ import annotations

import re
from typing import Any, Callable, Mapping

from harness.runtime.types import Snapshot, StepContext


def _guard_shelf_repeat(
    action: dict[str, Any],
    snapshot: Snapshot,
    user_text: str,
) -> dict[str, Any] | None:
    """Tránh gọi lặp `visual_triage_shelf` khi đã có `vision_shelf_result` (chống BudgetExceededError)."""
    if str(action.get("type") or "") != "visual_triage_shelf":
        return action
    m = re.search(r"SLOT_(\d+)", user_text)
    if not m:
        return action
    slot = m.group(1)
    refs = snapshot.get("refs") or []
    btn = next(
        (
            r for r in refs
            if str(r.get("role") or "") == "button"
            and re.search(rf"vị trí\s*{re.escape(slot)}\b", str(r.get("name") or ""), re.I)
        ),
        None,
    )
    if btn is not None:
        return {
            "type": "click_ref",
            "ref": str(btn.get("ref") or ""),
            "name": str(btn.get("name") or ""),
            "role": "button",
            "region": str(btn.get("region") or ""),
            "reason": f"đã có vision_shelf_result SLOT_{slot}, bấm rút ấn bản",
        }
    return None


def run_agent_step(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    llm_tools: Mapping[str, Callable[..., Any]],
) -> dict[str, Any] | None:
    """Thực thi vòng suy luận 1 bước bằng công cụ đo lường `llm_tools` (chỉ chạy ở chế độ `--live`).

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k AgentLoop   # $0, kiểm gọi llm_tools giả lập & trần 3 calls/bước

    Bản nền đang chạy (Naive Baseline):
      Gọi thật 1 lượt model chat ngay từ phút đầu (`compose_system_prompt` -> `call_chat` với
      `ctx["compressed_prompt"]` -> trả `resp.get("parsed")`) để toàn bộ lời gọi LLM nằm minh bạch
      trong tay đội (không giấu sau hậu trường). Mọi hành động trả về VẪN bắt buộc đi qua
      `security_gate` và `execute_action`.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Mọi lời gọi AI đi qua `llm_tools["call_chat"]` hoặc `llm_tools["call_decision"]` (được ghi sổ
        `ledger.jsonl`, bị chặn cứng tối đa `3` lần gọi/bước và trần `$0,35`/lượt chạy).
      - Trả về `dict` hành động có `"type"` hợp lệ (`click_ref`, `fill_ref`, `select_ref`, `check_ref`,
        `navigate`, `visual_triage_shelf`, `set_lock_wheels`, `request_handoff`, `wait`, `done`)
        hoặc `None` (nếu muốn fallback về luồng 1-call dự phòng của runtime).

    [Lựa chọn kiến trúc · Architecture Choice]:
      Giữ nguyên 1-call gọn nhẹ tiết kiệm chi phí, thêm nhánh retry sửa JSON khi model trả lỗi cú pháp,
      kết hợp `call_decision` để phân loại nhanh, hay dựng vòng 2-call *Planner (`2.5-flash-lite`) ->
      Verifier (`3.5-flash-lite`)* cho riêng bước nhạy cảm (vẫn trong trần 3 calls/bước)?
    """
    _ = snapshot
    sys_p = llm_tools["compose_system_prompt"](route.get("context_id"))
    user_text = str(ctx.get("compressed_prompt") or "")
    send_img = bool(route.get("send_image", False) and not route.get("use_visual_decision", False))
    valid_types = {
        "click_ref", "fill_ref", "select_ref", "check_ref", "navigate",
        "visual_triage_shelf", "set_lock_wheels", "request_handoff",
        "handoff", "wait", "done",
    }

    try:
        resp = llm_tools["call_chat"](
            system_prompt=sys_p,
            user_text=user_text,
            model=str(route.get("model") or ""),
            reasoning_effort=str(route.get("reasoning_effort") or "default"),
            max_output_tokens=route.get("max_output_tokens"),
            temperature=route.get("temperature"),
            send_image=send_img,
        )
        parsed = resp.get("parsed") if isinstance(resp, Mapping) else None
        if isinstance(parsed, Mapping):
            action = dict(parsed)
            if str(action.get("type") or "") in valid_types:
                guarded = _guard_shelf_repeat(action, snapshot, user_text)
                if guarded is not None:
                    return guarded
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ not in ("LLMContentError", "JSONDecodeError", "ValueError", "TypeError"):
            raise

    try:
        repair_resp = llm_tools["call_chat"](
            system_prompt=sys_p,
            user_text=(
                user_text
                + "\n\nMẪU TRẢ LỜI LẦN SỬA: Trả đúng một JSON object hợp lệ với một type"
                + " trong 10 mẫu click_ref/fill_ref/select_ref/check_ref/navigate/"
                + "visual_triage_shelf/set_lock_wheels/request_handoff/wait/done."
            ),
            model=str(route.get("model") or ""),
            reasoning_effort="none",
            max_output_tokens=None,
            temperature=0,
            send_image=send_img,
        )
        repaired = repair_resp.get("parsed") if isinstance(repair_resp, Mapping) else None
        if isinstance(repaired, Mapping):
            action = dict(repaired)
            if str(action.get("type") or "") in valid_types:
                return _guard_shelf_repeat(action, snapshot, user_text) or action
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ not in ("LLMContentError", "JSONDecodeError", "ValueError", "TypeError"):
            raise
        return None
    return None
