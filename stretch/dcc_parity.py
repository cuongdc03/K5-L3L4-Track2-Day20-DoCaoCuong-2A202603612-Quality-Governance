import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.harness import ci_matrix
from lib.io import read_jsonl, read_yaml, write_json
from lib.paths import CONTRACTS, FIXTURES, RESULTS, ROOT, SCHEMAS


DCC_VERSION = "1.2.12"


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("Thiếu uv: cần uv để chạy datacontract-cli (xem docs/STRETCH.md, S2)")
    command = [uv, "tool", "run", "--python", "3.12", "--from", f"datacontract-cli[duckdb]=={DCC_VERSION}",
               "datacontract"]
    candidates = {"minor_rename": "minor_rename", "major_unapproved": "major", "major_approved": "major"}
    with TemporaryDirectory() as scratch:
        core = ci_matrix(Path(scratch) / "core")
        # cwd khác thư mục repo để uv không đọc required-version của repo.
        cwd = Path(scratch)
        rows = []
        for case, candidate in candidates.items():
            proposed = FIXTURES / "cp3" / f"{candidate}.odcs.yaml"
            junit = out / f"dcc_{case}.xml"
            breaking = subprocess.run([*command, "breaking", str(CONTRACTS / "orders.odcs.yaml"), str(proposed)],
                                      cwd=cwd, capture_output=True, text=True)
            # Bảng orders thật theo cột của candidate để ci kiểm dữ liệu, không chỉ báo thiếu bảng.
            document = read_yaml(proposed)
            names = [col["name"] for col in document["schema"][0]["properties"]]
            database = Path(scratch) / f"{case}.duckdb"
            connection = duckdb.connect()
            # CLI dùng DuckDB cũ hơn: ghi file ở định dạng lưu trữ v1.4.0.
            connection.execute(f"ATTACH '{database}' AS lab (STORAGE_VERSION 'v1.4.0')")
            connection.execute("CREATE TABLE lab.orders (order_id VARCHAR, customer_id VARCHAR, "
                               f"{names[2]} VARCHAR, amount_vnd BIGINT, currency VARCHAR)")
            for row in read_jsonl(FIXTURES / "cp3/orders_v2.jsonl"):
                connection.execute("INSERT INTO lab.orders VALUES (?, ?, ?, ?, ?)",
                                   [row["order_id"], row["customer_id"], row["order_status"],
                                    row["amount_vnd"], row["currency"]])
            connection.close()
            document["servers"] = [{"server": "lab", "type": "duckdb", "database": str(database)}]
            runnable = Path(scratch) / f"{case}.odcs.yaml"
            runnable.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
            ci = subprocess.run([*command, "ci", str(runnable), "--server", "lab",
                                 "--output-format", "junit", "--output", str(junit)],
                                cwd=cwd, capture_output=True, text=True)
            rows.append({
                "case": case, "core": core[case].decision, "core_reason": core[case].reason,
                "breaking_exit": breaking.returncode, "ci_exit": ci.returncode,
                "breaking_tail": breaking.stdout.strip().splitlines()[-3:],
                "junit": junit.name,
            })
    explanation = (
        "datacontract-cli so cấu trúc và schema giữa hai hợp đồng (breaking) và chạy các kiểm tra "
        "trên server lab (ci). Nó không biết registry phê duyệt gắn digest của tệp candidate, danh sách "
        "consumer bắt buộc hay migration, nên đã báo breaking (mã 1) cả ở ca major_approved mà cổng core cho PASS, "
        "và ci (mã 0) đạt cả ở hai ca core BLOCK vì chỉ kiểm dữ liệu fixture theo schema của candidate. Phê duyệt là điều kiện của cổng core, không phải của CLI."
    )
    write_json(out / "dcc_parity.json", {"dcc_version": DCC_VERSION, "cases": rows, "explanation": explanation})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
