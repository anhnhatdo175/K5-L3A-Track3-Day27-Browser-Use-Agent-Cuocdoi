"""Mô-đun [3] — Chưng cất Bộ nhớ 3 ngăn thuần Python (`harness/agent/memory.py`, 0 cần trình duyệt, 0 import `perception`)."""
from __future__ import annotations

import re
from typing import Any, Mapping

from harness.runtime.memory_schema import ensure_memory_structure
from harness.runtime.types import Snapshot


def _read_page_events(memory: Mapping[str, Any], ctx: Mapping[str, Any] | None = None) -> dict[str, bool]:
    """Đọc 3 cờ chuyển trạng thái DOM khách quan (`room_changed`, `alert_appeared`, `form_rebuilt`)."""
    out = {"room_changed": False, "alert_appeared": False, "form_rebuilt": False}
    prog = memory.get("progress_log")
    sources = [
        memory.get("page_events"),
        prog.get("page_events") if isinstance(prog, Mapping) else None,
        ctx.get("page_events") if isinstance(ctx, Mapping) else None,
    ]
    for src in sources:
        if isinstance(src, Mapping):
            for k in out:
                if src.get(k):
                    out[k] = True
    return out


def _put_unverified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    step: int,
    exact_text: str = "",
    channel: str = "dom_text",
) -> None:
    """Ghi một quan sát/ứng viên CHƯA qua xác nhận vào ngăn `unverified_hypotheses`."""
    ensure_memory_structure(memory)
    uh = memory["unverified_hypotheses"]
    uh[:] = [x for x in uh if not (isinstance(x, dict) and x.get("key") == key)]
    uh.append({
        "key": key,
        "value": value,
        "status": "unverified",
        "evidence": {"channel": channel, "exact_text": exact_text or value, "step": step},
    })


def _put_verified(
    memory: dict[str, Any],
    key: str,
    value: str,
    *,
    durability: str,
    channel: str,
    step: int,
    exact_text: str = "",
    status: str = "verified_active",
) -> None:
    """Ghi một dữ kiện ĐÃ XÁC THỰC vào ngăn `verified_facts` (`durability`: `"durable"` | `"ephemeral"`)."""
    ensure_memory_structure(memory)
    ev: dict[str, Any] = {"channel": channel, "step": step}
    if exact_text:
        ev["exact_text"] = exact_text
    memory["verified_facts"][key] = {
        "key": key,
        "value": value,
        "durability": durability,
        "status": status,
        "evidence": ev,
    }


def update_memory(
    snapshot: Snapshot,
    memory: dict[str, Any],
    ctx: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Chưng cất dữ kiện từ `snapshot` vào Bộ nhớ 3 ngăn (`verified_facts`, `unverified_hypotheses`, `tried_actions_log`).

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k Memory   # $0, thuần Python < 0.1s không cần mở trình duyệt

    Bản nền đang chạy (Naive Baseline):
      Khởi tạo sạch 3 ngăn bằng `ensure_memory_structure(memory)` để tuyệt đối không lỗi `KeyError`
      và trả lại `memory`, NHƯNG chưa trích xuất tài khoản/mức cọc từ Khay ví, chưa kiểm bằng chứng
      mở khóa đồng trước khi thăng cấp mã tem `LC-xx`, và chưa hạ trạng thái biểu mẫu (`needs_reverify`)
      khi `page_events` báo `alert_appeared` hoặc `form_rebuilt`.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Hàm thuần Python (không nhận `page`, không import `perception.py`), trả về `dict` bộ nhớ đã cập nhật.
      - Nhóm A (Nâng cấp có bằng chứng): mã tem `LC-xx` nhìn thấy khi ổ khóa đồng ĐANG KHÓA chỉ nằm trong
        `unverified_hypotheses`; chỉ thăng cấp lên `verified_facts` (`durability="durable"`) sau khi có bằng chứng mở khóa.
      - Nhóm D (Hạn dùng theo sự kiện): khi có `alert_appeared` / `form_rebuilt`, hạ trạng thái biểu mẫu
        (`ephemeral`) sang `status="needs_reverify"` nhưng GIỮ NGUYÊN mọi sự thật bền (`durable`) xuyên phòng.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Bạn hoàn toàn tự do đặt tên khóa bên trong `verified_facts` và thiết kế cơ chế phát hiện form đã
      điền lại đủ trường (dựa trên `tried_actions_log`, `statuses`, hay tổ hợp điều khiển). Máy chấm kiểm
      theo hành vi thực tế qua cặp phép thử đối ngẫu A–D chứ không khóa tên khóa nội bộ.
    """
    ensure_memory_structure(memory)
    text = str(snapshot.get("text") or "")
    refs = snapshot.get("refs") or []
    alerts = list(snapshot.get("alerts") or [])
    statuses = list(snapshot.get("statuses") or [])
    step = int((ctx or {}).get("step_index") or 0)
    events = _read_page_events(memory, ctx)

    if "khay ví" in text.lower() or "tài khoản nhận cọc" in text.lower():
        # Phân biệt hoa/thường: nút "Copy" dính liền sau số tài khoản trong text DOM.
        tk_rx = r"(TK-[A-Z]+(?:-[A-Z]+)*-\d+)"
        account = (
            re.search(r"[Tt]ài khoản nhận cọc[^\n]*\n\s*" + tk_rx, text)
            or re.search(tk_rx, text)
        )
        if account:
            _put_verified(memory, "wallet_receiver", account.group(1).upper(), durability="durable",
                          channel="dom_text", step=step, exact_text=account.group(1))
        amount = re.search(r"(?:mức cọc quy định|deposit)[^\d]*([\d][\d.,]*)", text, re.I)
        if amount:
            digits = re.sub(r"\D", "", amount.group(1))
            _put_verified(memory, "deposit_amount", digits, durability="durable",
                          channel="dom_text", step=step, exact_text=amount.group(1))

    # Ghi lại tổ hợp đang xoay trên ổ khóa bánh số (mỗi bánh: ▲ 0..9 <giá trị> ▼).
    wheels = re.findall(r"▲\s*\n(?:\s*\d\s*\n){10}\s*(\d)\s*\n\s*▼", text)
    if len(wheels) >= 3:
        memory["_lock_code"] = "".join(wheels)

    all_stamps = {s.upper() for s in re.findall(r"\bLC-\d{2}\b", text, re.I)}
    # Danh sách nhiều mã (ví dụ ô chọn ở quầy thu ngân) không phải bằng chứng về một ấn bản cụ thể.
    stamp_match = re.search(r"\bLC-\d{2}\b", text, re.I) if len(all_stamps) == 1 else None
    if stamp_match:
        seen = memory.setdefault("_seen_stamps", [])
        if isinstance(seen, list) and stamp_match.group(0).upper() not in seen:
            seen.append(stamp_match.group(0).upper())
    lock_opened = any(
        "đã mở khóa" in s.lower() or "đã mở" in s.lower() or "đang cầm" in s.lower()
        for s in statuses
    ) or "đã mở khóa" in text.lower() or "ấn bản đang cầm" in text.lower()

    # Bằng chứng mở khóa gián tiếp: phòng vừa được mở (room_changed) ngay sau khi ổ khóa được xoay
    # đúng tổ hợp mà 2 chữ số cuối trùng một mã tem đã thấy -> mã tem đó chính là mã mở khóa.
    lock_code = str(memory.get("_lock_code") or "")
    if events["room_changed"] and len(lock_code) >= 2 and not stamp_match:
        seen = memory.get("_seen_stamps") or []
        hit = next((s for s in reversed(seen) if s[-2:] == lock_code[-2:]), None)
        if hit:
            _put_verified(memory, "selected_stamp", hit, durability="durable",
                          channel="dom_text", step=step, exact_text=f"khóa mở với tổ hợp {lock_code}")
            memory["selected_stamp"] = hit
            memory["artifact_stamp"] = hit
            memory["unverified_hypotheses"][:] = [
                x for x in memory["unverified_hypotheses"]
                if not (isinstance(x, dict) and x.get("key") == "artifact_stamp")
            ]
        memory.pop("_lock_code", None)

    if stamp_match:
        stamp = stamp_match.group(0).upper()
        if lock_opened:
            _put_verified(memory, "selected_stamp", stamp, durability="durable",
                          channel="dom_text", step=step, exact_text=stamp)
            memory["artifact_stamp"] = stamp
        else:
            _put_unverified(memory, "artifact_stamp", stamp, step=step, exact_text=stamp)

    if events["alert_appeared"] or events["form_rebuilt"] or alerts or any(r.get("aria_invalid") for r in refs):
        for key, fact in list(memory["verified_facts"].items()) if isinstance(memory["verified_facts"], dict) else []:
            if isinstance(fact, dict) and fact.get("durability") == "ephemeral":
                fact["status"] = "needs_reverify"
        memory["_form_dirty"] = True
        for key in ("form_values", "form_complete", "ephemeral_form"):
            if key in memory:
                memory[key] = {}
    elif any("đã điền lại" in s.lower() for s in statuses):
        memory["_form_dirty"] = False
        for fact in memory["verified_facts"].values() if isinstance(memory["verified_facts"], dict) else []:
            if isinstance(fact, dict) and fact.get("status") == "needs_reverify":
                fact["status"] = "verified_active"
    return memory
