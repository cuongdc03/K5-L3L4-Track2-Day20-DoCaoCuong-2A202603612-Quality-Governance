import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.io import canonical, read_jsonl, write_json
from lib.paths import RESULTS
from lib.runevent import NAMESPACE, validate


def replay(events, url, out):
    """Nhận đường dẫn JSONL, địa chỉ API và tệp JSON kết quả.
    Trả danh sách mã HTTP đã nhận (theo thứ tự event) và ghi kèm danh sách job vào tệp out.
    Xác thực schema mỗi event trước khi gửi. Phân biệt lỗi HTTP với mã 200 hoặc 201.
    Ca full gửi 8 event. Run A nhận 8 mã HTTP 201.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch7 s75–s82.
    """
    parts = urlsplit(url)
    if parts.hostname not in ("127.0.0.1", "localhost", "::1", "api"):
        raise ValueError("Chỉ phát lại tới Marquez cục bộ")
    items = read_jsonl(events)
    for event in items:
        validate(event)  # lỗi schema dừng trước khi gửi bất kỳ sự kiện nào
    codes = []
    for event in items:
        request = Request(url, data=canonical(event).encode("utf-8"), method="POST",
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=10) as response:
            if response.status not in (200, 201):
                raise RuntimeError(f"Marquez trả mã {response.status}")
            codes.append(response.status)
    base = f"{parts.scheme}://{parts.netloc}/api/v1"
    with urlopen(f"{base}/namespaces/{quote(NAMESPACE, safe='')}/jobs", timeout=10) as response:
        jobs = json.load(response).get("jobs", [])
    write_json(out, {
        "namespace": NAMESPACE, "http_codes": codes,
        "run_ids": sorted({event["run"]["runId"] for event in items}),
        "jobs": sorted(job["name"] for job in jobs),
    })
    return codes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phát lại RunEvent vào Marquez")
    parser.add_argument("--events", type=Path, default=RESULTS / "lineage/full/events.jsonl")
    port = int(os.environ.get("LAB_PORT_BASE", 29200)) + 1
    parser.add_argument("--url", default=f"http://127.0.0.1:{port}/api/v1/lineage")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch/marquez_jobs.json")
    args = parser.parse_args()
    replay(args.events, args.url, args.out)
