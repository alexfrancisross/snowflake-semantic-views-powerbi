// Dimension-level named filter IS_OPEN combined with an ordinary dimension filter:
// WHERE "IS_OPEN" = TRUE AND "REGION_NAME" = 'EUROPE'.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    View = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data]{[name = "SV_V2_ORDERS"]}[Data],
    Filtered = Table.SelectRows(Table.SelectColumns(View, {"REGION_NAME", "ORDER_COUNT", "URGENT_ONLY", "IS_OPEN"}), each [IS_OPEN] and [REGION_NAME] = "EUROPE"),
    Grouped = Table.Group(Filtered, {"REGION_NAME"}, {{"Orders", each List.Sum([ORDER_COUNT]), type number}})
in
    Table.Sort(Grouped, {"REGION_NAME"})
