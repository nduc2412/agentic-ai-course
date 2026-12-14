"""Bước 4 - Vòng lặp Helpdesk Agent có ngân sách bước và bộ phát hiện lặp (dựa trên s1_03 & s1_04).

Chạy offline:
    python my_agent/agent.py
    python my_agent/agent.py --budget 6 --max-repeats 2
    python my_agent/agent.py --real
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from intent import CustomerIntent, classify_intent  # noqa: E402
from llm import assistant_msg, chat, mode, tool_msg, tool_results  # noqa: E402
from tools import TOOL_SCHEMAS, TOOLS  # noqa: E402

SYSTEM_PROMPT = (
    "Bạn là nhân viên CSKH Helpdesk của TechGear VN. "
    "Hãy dùng các tool tra cứu (lookup_order, lookup_inventory) để lấy dữ liệu chính xác "
    "trước khi trả lời khách hàng. Trả lời ngắn gọn, lịch sự bằng tiếng Việt."
)


def _guess_product_query(text: str) -> str:
    lower = text.lower()
    for keyword in ("keychron k2", "mx master 3s", "wh-1000xm5", "anker 65w", "keychron", "logitech", "sony", "anker"):
        if keyword in lower:
            return keyword
    return text


def make_fake_agent(intent_obj: CustomerIntent, question: str):
    """Model giả lập offline cho vòng lặp agent dựa trên kết quả phân loại ý định."""

    def fake(messages, tools=None):
        seen = tool_results(messages)

        if not seen:
            if intent_obj.intent == "check_order":
                if intent_obj.order_id or intent_obj.phone:
                    args = {}
                    if intent_obj.order_id:
                        args["order_id"] = intent_obj.order_id
                    if intent_obj.phone:
                        args["phone"] = intent_obj.phone
                    return {
                        "content": None,
                        "tool_calls": [{"id": "c1", "name": "lookup_order", "args": args}],
                    }
                return {
                    "content": "Bạn vui lòng cung cấp mã đơn hàng (ví dụ TG1024) hoặc số điện thoại để TechGear VN kiểm tra nhé.",
                    "tool_calls": [],
                }

            if intent_obj.intent == "check_inventory":
                query = _guess_product_query(question)
                return {
                    "content": None,
                    "tool_calls": [{"id": "c1", "name": "lookup_inventory", "args": {"query": query}}],
                }

            if intent_obj.intent == "return_warranty":
                return {
                    "content": (
                        "TechGear VN hỗ trợ đổi mới trong 7 ngày nếu có lỗi phần cứng và bảo hành chính hãng 12 tháng. "
                        "Bạn vui lòng gửi mã đơn hàng để nhân viên tạo phiếu bảo hành nhé."
                    ),
                    "tool_calls": [],
                }

            if intent_obj.intent == "modify_cancel_order" and (intent_obj.order_id or intent_obj.phone):
                args = {"order_id": intent_obj.order_id} if intent_obj.order_id else {"phone": intent_obj.phone}
                return {
                    "content": None,
                    "tool_calls": [{"id": "c1", "name": "lookup_order", "args": args}],
                }

            return {
                "content": "Yêu cầu của bạn đã được ghi nhận và chuyển cho nhân viên CSKH TechGear VN hỗ trợ trực tiếp.",
                "tool_calls": [],
            }

        obs = seen[-1]
        if "orders" in obs:
            order = obs["orders"][0]
            if intent_obj.intent == "modify_cancel_order":
                return {
                    "content": (
                        f"Đơn {order['order_id']} hiện ở trạng thái '{order['status']}'. "
                        "Mình đã chuyển yêu cầu thay đổi/hủy đơn sang nhân viên xử lý ngay cho bạn."
                    ),
                    "tool_calls": [],
                }
            return {
                "content": (
                    f"Đơn hàng {order['order_id']} ({', '.join(order['items'])}) hiện đang ở trạng thái "
                    f"'{order['status']}' qua {order['carrier']}, dự kiến giao ngày {order['eta']}."
                ),
                "tool_calls": [],
            }

        if "items" in obs:
            item = obs["items"][0]
            if item["stock"] > 0:
                return {
                    "content": (
                        f"Sản phẩm {item['name']} (SKU: {item['sku']}) hiện còn {item['stock']} chiếc, "
                        f"giá bán {item['price_vnd']:,}đ."
                    ),
                    "tool_calls": [],
                }
            return {
                "content": (
                    f"Sản phẩm {item['name']} (SKU: {item['sku']}) hiện tạm hết hàng (tồn kho: 0). "
                    "Bạn có muốn để lại SĐT để shop báo ngay khi hàng về không?"
                ),
                "tool_calls": [],
            }

        return {
            "content": obs.get("message") or "Không tìm thấy thông tin phù hợp. Bạn vui lòng kiểm tra lại giúp shop nhé.",
            "tool_calls": [],
        }

    return fake


def run_agent(
    question: str,
    budget: int = 6,
    max_repeats: int = 2,
    fake_fn=None,
) -> dict:
    """Chạy vòng lặp Helpdesk Agent với step budget và loop detector."""
    intent_obj = classify_intent(question)
    logs = [f"intent: {intent_obj.model_dump()}"]

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Khách hỏi: {question}\nPhân loại ý định: {json.dumps(intent_obj.model_dump(), ensure_ascii=False)}",
        },
    ]

    handler = fake_fn or make_fake_agent(intent_obj, question)
    seen_calls: dict[str, int] = {}

    for step in range(1, budget + 1):
        reply = chat(messages, TOOL_SCHEMAS, fake=handler)
        messages.append(assistant_msg(reply))

        if not reply["tool_calls"]:
            return {
                "status": "DONE",
                "steps": step,
                "intent": intent_obj.model_dump(),
                "logs": logs,
                "answer": reply["content"] or "",
            }

        for call in reply["tool_calls"]:
            call_key = call["name"] + json.dumps(call["args"], sort_keys=True, ensure_ascii=False)
            seen_calls[call_key] = seen_calls.get(call_key, 0) + 1
            if max_repeats and seen_calls[call_key] > max_repeats:
                logs.append(f"step {step}: LOOP DETECTED ({call['name']} x{seen_calls[call_key]})")
                return {
                    "status": "LOOP_DETECTED",
                    "steps": step,
                    "intent": intent_obj.model_dump(),
                    "logs": logs,
                    "answer": "Phát hiện vòng lặp gọi tool, dừng sớm và chuyển cho nhân viên CSKH xử lý.",
                }

            fn = TOOLS.get(call["name"])
            result = fn(**call["args"]) if fn else {"error": f"unknown tool {call['name']}"}
            logs.append(f"step {step}: {call['name']}({call['args']}) -> {result}")
            messages.append(tool_msg(call["id"], result))

    return {
        "status": "BUDGET_EXHAUSTED",
        "steps": budget,
        "intent": intent_obj.model_dump(),
        "logs": logs,
        "answer": f"Đã hết ngân sách {budget} bước mà chưa có câu trả lời cuối cùng.",
    }


SAMPLE_QUESTIONS = [
    "Đơn hàng TG1024 của mình giao tới đâu rồi shop? SĐT 0901 234 567.",
    "Bàn phím cơ Keychron K2 bản switch Brown còn hàng không ạ?",
    "Cho mình kiểm tra đơn theo số 0912345678, mình muốn đổi địa chỉ giao hàng.",
]


def format_run(idx: int, question: str, out: dict) -> str:
    lines = [
        f"=== Câu hỏi {idx}: {question} ===",
        *[f"  {line}" for line in out["logs"]],
        f"  [{out['status']} sau {out['steps']} bước] Trả lời: {out['answer']}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=6, help="Ngân sách tối đa số bước")
    ap.add_argument("--max-repeats", type=int, default=2, help="Số lần lặp tối đa 1 tool call")
    ap.add_argument("--save", type=str, default="", help="Đường dẫn file để lưu output")
    args = ap.parse_args()

    blocks = [f"mode: {mode()} | budget={args.budget} | max_repeats={args.max_repeats}\n"]
    for i, q in enumerate(SAMPLE_QUESTIONS, 1):
        result = run_agent(q, budget=args.budget, max_repeats=args.max_repeats)
        blocks.append(format_run(i, q, result))

    # Kiểm thử nhanh bộ phát hiện lặp (giống s1_04)
    def fake_stuck_loop(messages, tools=None):
        return {
            "content": None,
            "tool_calls": [{"id": f"loop_{len(messages)}", "name": "lookup_order", "args": {"order_id": "TG9999"}}],
        }

    loop_res = run_agent(
        "Kiểm tra giúp mình đơn TG9999",
        budget=args.budget,
        max_repeats=args.max_repeats,
        fake_fn=fake_stuck_loop,
    )
    blocks.append("\n--- Kiểm thử bộ phát hiện lặp (Loop Detector) ---")
    blocks.append(format_run(4, "Kiểm tra giúp mình đơn TG9999 (giả lập lỗi lặp)", loop_res))

    report = "\n\n".join(blocks) + "\n"
    print(report)

    if args.save:
        out_path = Path(args.save)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report, encoding="utf-8")
        print(f"Đã lưu output vào: {out_path}")
