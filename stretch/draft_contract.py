import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.contracts import load_contract
from lib.io import canonical, read_jsonl, write_json, write_text
from lib.llm import draft
from lib.paths import CONTRACTS, DATA, RESULTS
from stretch.draft_review import review


def run(out):
    """Nhận thư mục results cần ghi bản nháp, đối chiếu và usage.
    Trả danh sách vấn đề từ bản nháp so với hợp đồng chuẩn.
    Xử lý YAML sai hoặc YAML bọc trong code fence. Mặc định mock.
    Mẫu tối đa 50 lần nhận cho bản nháp mock có 4 sai lệch.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    out = Path(out)
    orders = load_contract(CONTRACTS / "orders.odcs.yaml")
    customers = load_contract(CONTRACTS / "customers.odcs.yaml")
    allowed = ("order_id", "status", "amount_vnd", "currency", "event_at")
    sample = [{key: row["after"][key] for key in allowed}
              for row in read_jsonl(DATA / "integration/order_events.jsonl")[:50]
              if isinstance(row.get("after"), dict) and all(key in row["after"] for key in allowed)]
    messages = [
        {"role": "system", "content": "Bạn viết hợp đồng dữ liệu ODCS v3.2.0 dạng YAML. Chỉ trả YAML."},
        {"role": "user", "content": "Từ các lần nhận mẫu sau, viết hợp đồng ODCS với khóa "
                                    "apiVersion, kind, id, name, version, schema[0].properties "
                                    "(name, logicalType, required, primaryKey, enum):\n" + canonical(sample)},
    ]
    reply = draft(messages, out)
    write_text(out / "draft.odcs.yaml", reply)
    text = reply.strip()
    fence = re.match(r"\A```[A-Za-z]*\n(.*?)\n?```\Z", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    try:
        document = yaml.safe_load(text)
        issues = review(document, orders, customers)
    except (yaml.YAMLError, KeyError, IndexError, TypeError, AttributeError):
        issues = ["INVALID_DRAFT"]
    write_json(out / "draft_review.json", {"issues": issues, "sample_size": len(sample)})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
