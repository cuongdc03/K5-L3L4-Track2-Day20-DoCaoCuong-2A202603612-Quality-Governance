from lib.db import STATUSES


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import great_expectations.expectations as gxe
    import pandas as pd

    frame = pd.DataFrame(rows)
    context = gx.get_context(mode="ephemeral")
    asset = context.data_sources.add_pandas("lab").add_dataframe_asset("orders")
    batch = asset.add_batch_definition_whole_dataframe("whole")
    suite = context.suites.add(gx.ExpectationSuite(name="q03_q05"))
    for expectation in (
        # Q03: customer_id không NULL và không chỉ gồm ký tự trắng
        gxe.ExpectColumnValuesToNotBeNull(column="customer_id"),
        gxe.ExpectColumnValuesToNotMatchRegex(column="customer_id", regex=r"^\s*$"),
        # Q04: kiểu số nguyên gốc, không âm, trạng thái trong miền
        gxe.ExpectColumnValuesToBeInTypeList(column="amount_vnd", type_list=["int64", "int", "INTEGER"]),
        gxe.ExpectColumnValuesToBeBetween(column="amount_vnd", min_value=0),
        gxe.ExpectColumnValuesToBeInSet(column="status", value_set=sorted(STATUSES)),
        # Q05: khóa ghép (order_id, source_seq) duy nhất
        gxe.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"]),
    ):
        suite.add_expectation(expectation)
    definition = context.validation_definitions.add(
        gx.ValidationDefinition(name="q03_q05_validation", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(
        gx.Checkpoint(name="q03_q05_checkpoint", validation_definitions=[definition]))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
