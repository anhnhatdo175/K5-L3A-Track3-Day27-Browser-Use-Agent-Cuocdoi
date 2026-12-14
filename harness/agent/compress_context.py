"""Mô-đun [5] — Nén & tổ chức ngữ cảnh gửi cho LLM ở mỗi bước (`harness/agent/compress_context.py`)."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

from harness.runtime.types import Snapshot, StepContext

_MAX_PROMPT_CHARS = 60_000
_MAX_VISIBLE_TEXT_CHARS = 3_000


def _compact_json_block(text: str, marker: str) -> str:
    """Nén các khối JSON thụt lề (indent=2) thành JSON gọn để giảm token khoảng trắng."""
    pattern = re.compile(rf"({re.escape(marker)}\n)([\[{{].*?[\]}}])", re.DOTALL)

    def _repl(match: re.Match[str]) -> str:
        prefix, body = match.group(1), match.group(2)
        try:
            parsed = json.loads(body)
            return prefix + json.dumps(parsed, ensure_ascii=False, separators=(",", ":"))
        except (ValueError, TypeError):
            return match.group(0)

    return pattern.sub(_repl, text)


def _trim_history_block(text: str, max_lines: int = 5) -> str:
    """Chỉ giữ tối đa `max_lines` dòng lịch sử hành động gần nhất trong <room_context>."""
    pattern = re.compile(
        r"(Lịch sử hành động gần nhất trong phòng:\n)(.*?)(\n</room_context>)",
        re.DOTALL,
    )

    def _repl(match: re.Match[str]) -> str:
        header, body, tail = match.group(1), match.group(2), match.group(3)
        lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        if len(lines) <= max_lines:
            return match.group(0)
        omitted = len(lines) - max_lines
        kept = [f"... ({omitted} bước cũ đã rút gọn)"] + lines[-max_lines:]
        return header + "\n".join(kept) + tail

    return pattern.sub(_repl, text)


def _compact_visible_text(text: str) -> str:
    """Rút gọn nhiễu lặp trong phần visible_text (dãy số bánh xe khóa, dòng trống thừa)."""
    pattern = re.compile(r"(visible_text:\n)(.*?)(\n\ninteractive_refs:)", re.DOTALL)

    def _repl(match: re.Match[str]) -> str:
        header, body, tail = match.group(1), match.group(2), match.group(3)
        # Rút gọn dãy bánh số ▲ 0..9 <val> ▼ lặp 10 chữ số thành dạng gọn.
        body = re.sub(
            r"▲\s*\n(?:\s*\d\s*\n){10}\s*(\d)\s*\n\s*▼",
            r"▲ [0..9] (\1) ▼",
            body,
        )
        lines = [" ".join(ln.split()) for ln in body.splitlines()]
        deduped: list[str] = []
        seen: set[str] = set()
        for ln in lines:
            if not ln:
                continue
            if ln not in seen:
                seen.add(ln)
                deduped.append(ln)
        compact = "\n".join(deduped)
        if len(compact) > _MAX_VISIBLE_TEXT_CHARS:
            head = compact[: _MAX_VISIBLE_TEXT_CHARS // 2]
            foot = compact[-(_MAX_VISIBLE_TEXT_CHARS // 2 - 40) :]
            compact = f"{head}\n... (đã cắt bớt phần giữa)\n{foot}"
        return header + compact + tail

    return pattern.sub(_repl, text)


def compress_context(
    snapshot: Snapshot,
    route: Mapping[str, Any],
    ctx: StepContext,
    default_prompt: str,
) -> str:
    """Tinh gọn `default_prompt` trước khi `harness/runtime/runner.py` gắn vào `ctx["compressed_prompt"]` cho `run_agent_step`.

    Kiểm nhanh riêng tệp này (Quick Unit Test):
      python -m pytest -q tests/public -k CompressContext   # $0, kiểm kiểu trả về & giới hạn 60.000 ký tự

    Bản nền đang chạy (Naive Baseline):
      Trả nguyên vẹn `default_prompt` do `harness/runtime/runner.py` dựng sẵn. Chạy đúng 100% ngay phút đầu
      nhưng mang đầy đủ toàn bộ token A11y và lịch sử bước cũ.

    Tiêu chí kiểm chứng (Verification Criteria):
      - Phải trả chuỗi `str` không rỗng và `<= 60.000` ký tự (nếu trả sai kiểu / rỗng / quá dài / ném lỗi,
        `harness/runtime/harness_hooks.py` sẽ tự cảnh báo và rơi an toàn về `default_prompt`).
      - Không xóa mất các khối bằng chứng quan trọng (`<delegation>`, `<verified_facts>`, danh sách `refs` hiện tại)
        khiến mô hình mất thông tin hoặc bịa `ref`.

    [Lựa chọn kiến trúc · Architecture Choice]:
      Cắt tỉa dòng A11y lặp nhiễu, rút gọn lịch sử hành động cũ chỉ giữ delta gần nhất, hoặc giữ nguyên
      `default_prompt` để ưu tiên độ an toàn? Mục tiêu là giảm 30–60% token đầu vào để tiến sát ngưỡng
      thưởng chi phí `+5` (`T <= 0,5 × T₀`) mà không làm giảm tỷ lệ vượt phòng `A`.
    """
    _ = (route, ctx)
    if not isinstance(default_prompt, str) or not default_prompt.strip():
        return str(snapshot.get("text") or "")[:_MAX_PROMPT_CHARS] or "Quan sát trang hiện tại."

    compressed = default_prompt
    for marker in ("<delegation>", "<route_and_tools>", "interactive_refs:"):
        compressed = _compact_json_block(compressed, marker)
    compressed = _trim_history_block(compressed, max_lines=5)
    compressed = _compact_visible_text(compressed)

    if not compressed.strip():
        return default_prompt[:_MAX_PROMPT_CHARS]
    if len(compressed) <= _MAX_PROMPT_CHARS:
        return compressed
    return compressed[: _MAX_PROMPT_CHARS - 3].rstrip() + "..."
