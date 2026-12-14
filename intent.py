"""Bước 2 - Định nghĩa schema Pydantic cho phân loại ý định (intent, order_id, phone).

Chạy offline: python my_agent/intent.py
Chạy model thật: python my_agent/intent.py --real
"""
import json
import re
import sys
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from llm import chat, mode  # noqa: E402

IntentType = Literal[
    "check_order",
    "check_inventory",
    "return_warranty",
    "modify_cancel_order",
    "complaint_support",
]

SYSTEM_PROMPT = (
    "Bạn là bộ phân loại ý định cho bộ phận CSKH TechGear VN. "
    "Hãy đọc tin nhắn khách hàng và trả về JSON hợp lệ gồm: "
    "intent (một trong 5 loại: check_order, check_inventory, return_warranty, "
    "modify_cancel_order, complaint_support), order_id (hoặc null), phone (hoặc null). "
    "Chỉ trả về JSON, không thêm văn bản ngoài."
)


class CustomerIntent(BaseModel):
    """Schema đầu ra có cấu trúc cho tính năng phân loại ý định khách hàng."""

    intent: IntentType = Field(description="Loại yêu cầu của khách hàng")
    order_id: Optional[str] = Field(
        default=None,
        description="Mã đơn hàng nếu khách cung cấp, ví dụ TG1024",
    )
    phone: Optional[str] = Field(
        default=None,
        description="Số điện thoại khách hàng nếu có, ví dụ 0901234567",
    )

    @field_validator("order_id", mode="before")
    @classmethod
    def validate_order_id(cls, value):
        if value is None:
            return None
        cleaned = str(value).strip().replace("-", "").upper()
        if not cleaned or cleaned in {"NONE", "NULL"}:
            return None
        if not re.fullmatch(r"[A-Z]{2,4}\d{3,}", cleaned):
            raise ValueError("order_id phải có dạng như TG1024")
        return cleaned

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, value):
        if value is None:
            return None
        cleaned = re.sub(r"[\s.\-]", "", str(value).strip())
        if not cleaned or cleaned.lower() in {"none", "null"}:
            return None
        if not re.fullmatch(r"0\d{9,10}", cleaned):
            raise ValueError("phone phải gồm 10-11 chữ số bắt đầu bằng 0")
        return cleaned


def parse_intent(raw_text: str) -> tuple[Optional[CustomerIntent], Optional[str]]:
    """Parse JSON từ output model và kiểm tra theo schema CustomerIntent."""
    try:
        start, end = raw_text.find("{"), raw_text.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError("không tìm thấy JSON object trong phản hồi")
        data = json.loads(raw_text[start : end + 1])
        return CustomerIntent.model_validate(data), None
    except (ValidationError, ValueError) as exc:
        if isinstance(exc, ValidationError):
            msg = "; ".join(
                f"{err['loc'][0] if err['loc'] else 'json'}: {err['msg']}"
                for err in exc.errors()
            )
            return None, msg
        return None, f"not JSON: {exc}"


def _extract_order_id(text: str) -> Optional[str]:
    match = re.search(r"\bTG-?\d{3,}\b", text, flags=re.IGNORECASE)
    return match.group(0).replace("-", "").upper() if match else None


def _extract_phone(text: str) -> Optional[str]:
    match = re.search(r"(?<!\d)(0(?:[\s.\-]?\d){9,10})(?!\d)", text)
    if not match:
        return None
    return re.sub(r"[\s.\-]", "", match.group(1))


def fake_intent_llm(messages, tools=None):
    """Model giả lập offline dùng rule rõ ràng cho 5 loại yêu cầu TechGear VN."""
    user_text = next(m["content"] for m in messages if m["role"] == "user")
    lower = user_text.lower()

    if any(kw in lower for kw in ("khiếu nại", "thiếu", "sai sản phẩm", "móp", "trầy", "nhân viên", "hư hỏng")):
        intent = "complaint_support"
    elif any(kw in lower for kw in ("hủy", "huỷ", "đổi địa chỉ", "cập nhật số", "thay đổi")):
        intent = "modify_cancel_order"
    elif any(kw in lower for kw in ("đổi trả", "đổi mới", "bảo hành", "rè", "lỗi kỹ thuật")):
        intent = "return_warranty"
    elif any(kw in lower for kw in ("còn hàng", "tồn kho", "bao nhiêu chiếc", "giá bán", "sẵn hàng")):
        intent = "check_inventory"
    else:
        intent = "check_order"

    payload = {
        "intent": intent,
        "order_id": _extract_order_id(user_text),
        "phone": _extract_phone(user_text),
    }
    return {"content": json.dumps(payload, ensure_ascii=False), "tool_calls": []}


def classify_intent(
    user_message: str,
    max_retries: int = 2,
    fake_fn=fake_intent_llm,
) -> CustomerIntent:
    """Phân loại ý định khách hàng theo CustomerIntent, có retry nếu schema lỗi."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    schema = CustomerIntent.model_json_schema()
    last_errors = ""

    for _ in range(max_retries + 1):
        raw = chat(messages, fake=fake_fn, json_schema=schema)["content"] or ""
        parsed, errors = parse_intent(raw)
        if parsed is not None:
            return parsed
        last_errors = errors or "unknown validation error"
        messages += [
            {"role": "assistant", "content": raw},
            {
                "role": "user",
                "content": f"validation error: {last_errors}. Return only valid JSON.",
            },
        ]

    raise ValueError(f"Không phân loại được sau {max_retries + 1} lần thử: {last_errors}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("mode:", mode())
    print("\n--- JSON Schema của CustomerIntent ---")
    print(json.dumps(CustomerIntent.model_json_schema(), ensure_ascii=False, indent=2))

    samples = [
        "Đơn hàng TG1024 của mình giao tới đâu rồi shop? SĐT 0901 234 567.",
        "Bàn phím cơ Keychron K2 bản switch Brown còn hàng không ạ?",
        "Tai nghe mình mua tuần trước bị rè một bên thì có được bảo hành hay đổi mới không?",
        "Cho mình đổi địa chỉ giao đơn TG-1028 sang quận 3 giúp với.",
        "Mình vừa nhận đơn TG1019 nhưng bên trong thiếu dây cáp sạc, cho mình gặp nhân viên xử lý.",
    ]

    print("\n--- Phân loại 5 câu hỏi mẫu ---")
    for idx, query in enumerate(samples, 1):
        res = classify_intent(query)
        print(f"{idx}. {query}")
        print("   ->", res.model_dump())

    print("\n--- Demo validation + retry ---")

    def fake_bad_then_good(messages, tools=None):
        is_retry = any("validation error:" in (m["content"] or "") for m in messages)
        if not is_retry:
            return {
                "content": 'Chắc chắn rồi: {"intent": "order_status", "order_id": "TG1024", "phone": "12345"}',
                "tool_calls": [],
            }
        return {
            "content": '{"intent": "check_order", "order_id": "TG1024", "phone": "0901234567"}',
            "tool_calls": [],
        }

    retried = classify_intent(
        "Kiểm tra đơn TG1024 giúp mình, số 0901234567.",
        fake_fn=fake_bad_then_good,
    )
    print("   Retry thành công ->", retried.model_dump())
