from lib.contracts import contract_columns, contract_primary_key, enum
from lib.types import Contract


def review(document: dict, orders: Contract, customers: Contract) -> list[str]:
    """Nhận document ODCS dự thảo (dict đọc từ YAML) và hai đối tượng Contract chuẩn
    (lib.contracts.load_contract), không phải dict.
    Trả danh sách mã sai lệch, mỗi mã tối đa một lần: PHONE_CLASSIFICATION (nhãn phone khác
    customers), AMOUNT_REQUIRED (required của amount_vnd khác orders), STATUS_ENUM (miền status
    khác orders), PRIMARY_KEY (khóa chính khác orders). Bản nháp không đọc được thành hợp đồng
    được ghi nhận ở run() bằng mã INVALID_DRAFT.
    So cả thuộc tính thiếu và miền enum thiếu giá trị.
    Bản nháp mock có 4 sai lệch, trong đó enum status thiếu 1 giá trị.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    cols = {col["name"]: col for col in document["schema"][0]["properties"]}
    own = Contract(document, "")
    issues = []

    def different(name, left, right):
        return left != right

    phone = cols.get("phone", {}).get("classification")
    reference = {c["name"]: c for c in customers.document["schema"][0]["properties"]}
    if phone != reference["phone"].get("classification"):
        issues.append("PHONE_CLASSIFICATION")
    orders_cols = contract_columns(orders)
    if bool(cols.get("amount_vnd", {}).get("required")) != bool(orders_cols["amount_vnd"].get("required")):
        issues.append("AMOUNT_REQUIRED")
    status = cols.get("status")
    expected_enum = enum(orders_cols["status"])
    if status is None or set(enum(status) or []) != set(expected_enum or []):
        issues.append("STATUS_ENUM")
    if contract_primary_key(own) != contract_primary_key(orders):
        issues.append("PRIMARY_KEY")
    return issues
