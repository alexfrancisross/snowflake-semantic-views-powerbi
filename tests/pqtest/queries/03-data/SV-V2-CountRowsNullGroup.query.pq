// COUNTROWS counts the rows of the group where the counted dimension is NULL: it renders as
// COUNT(IFF("<dimension>" IS NULL, 0, 1)), not COUNT("<dimension>"), which returns 0 there.
// PRIORITY_OR_NULL is NULL for 5-LOW orders; at the orders grain the row count equals ORDER_COUNT.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    View = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data]{[name = "SV_V2_ORDERS"]}[Data],
    Grouped = Table.Group(Table.SelectColumns(View, {"PRIORITY_OR_NULL", "ORDER_COUNT"}), {"PRIORITY_OR_NULL"},
        {{"RowCount", each Table.RowCount(_), Int64.Type}, {"Orders", each List.Sum([ORDER_COUNT]), type number}}),
    Sorted = Table.Sort(Grouped, {{"PRIORITY_OR_NULL", Order.Ascending}}),
    NullGroup = Table.SelectRows(Sorted, each [PRIORITY_OR_NULL] = null){0}
in
    [
        Rows = Table.ToRecords(Sorted),
        NullGroupCounted = NullGroup[RowCount] > 0,
        RowCountsMatchOrderCount = List.AllTrue(Table.TransformRows(Sorted, each [RowCount] = [Orders]))
    ]
