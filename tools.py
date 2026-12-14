"""Bước 3 - 2 Tool đọc dữ liệu giả JSON: tra đơn hàng và tra tồn kho (tính năng 2).

Chạy thử: python my_agent/tools.py
"""
import json
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from llm import tool_schema  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent / "data"


def _load_json(filename: str) -> list[dict]:
    path = DATA_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))


def lookup_order(order_id: Optional[str] = None, phone: Optional[str] = None) -> dict:
    """Tra cứu đơn hàng theo mã đơn (order_id) hoặc số điện thoại (phone)."""
    orders = _load_json("orders.json")
    norm_id = order_id.strip().replace("-", "").upper() if order_id else None
    norm_phone = "".join(ch for ch in phone if ch.isdigit()) if phone else None

    if not norm_id and not norm_phone:
        return {"found": False, "error": "Cần cung cấp order_id hoặc phone để tra cứu."}

    matches = []
    for order in orders:
        if norm_id and order["order_id"].upper() == norm_id:
            matches.append(order)
        elif norm_phone and order["phone"] == norm_phone:
            matches.append(order)

    if not matches:
        return {
            "found": False,
            "order_id": norm_id,
            "phone": norm_phone,
            "message": "Không tìm thấy đơn hàng phù hợp.",
        }
    return {"found": True, "orders": matches}


def lookup_inventory(query: str) -> dict:
    """Tra cứu tồn kho sản phẩm theo từ khóa tên sản phẩm hoặc mã SKU."""
    items = _load_json("inventory.json")
    q = query.strip().lower()
    if not q:
        return {"found": False, "error": "Cần nhập tên sản phẩm hoặc mã SKU."}

    tokens = [t for t in q.split() if len(t) >= 2]
    matches = []
    for item in items:
        haystack = f"{item['sku']} {item['name']} {item['category']}".lower()
        if q in haystack or (tokens and any(tok in haystack for tok in tokens)):
            matches.append(item)

    if not matches:
        return {"found": False, "query": query, "message": "Không tìm thấy sản phẩm trong kho."}
    return {"found": True, "items": matches}


TOOLS = {
    "lookup_order": lookup_order,
    "lookup_inventory": lookup_inventory,
}

TOOL_SCHEMAS = [
    tool_schema(
        "lookup_order",
        "Tra cứu trạng thái đơn hàng theo mã đơn (order_id) hoặc số điện thoại (phone).",
        {
            "order_id": {"type": "string", "description": "Mã đơn hàng, ví dụ TG1024"},
            "phone": {"type": "string", "description": "Số điện thoại khách hàng, ví dụ 0901234567"},
        },
        required=[],
    ),
    tool_schema(
        "lookup_inventory",
        "Tra cứu số lượng tồn kho và giá bán của sản phẩm theo tên hoặc mã SKU.",
        {
            "query": {"type": "string", "description": "Tên sản phẩm hoặc mã SKU, ví dụ Keychron K2"},
        },
        required=["query"],
    ),
]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("1) Tra đơn theo order_id='TG1024':")
    print("  ", lookup_order(order_id="TG1024"))

    print("2) Tra đơn theo phone='0912345678':")
    print("  ", lookup_order(phone="0912345678"))

    print("3) Tra tồn kho 'Keychron K2':")
    print("  ", lookup_inventory("Keychron K2"))

    print("4) Tra tồn kho 'Sony WH-1000XM5' (hết hàng):")
    print("  ", lookup_inventory("Sony WH-1000XM5"))
