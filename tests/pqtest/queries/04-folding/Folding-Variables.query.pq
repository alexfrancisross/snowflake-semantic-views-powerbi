// Variables mode folds filter, group, sort and top-N into one SEMANTIC_VIEW() query
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_VARIABLES (parameters)"]}[Data](#date(1996, 6, 30), null, null, 300000),
    Selected = Table.SelectColumns(View, {"PRICE_TIER", "ERA", "TOTAL_REVENUE"}),
    Filtered = Table.SelectRows(Selected, each [ERA] = "RECENT"),
    Grouped = Table.Group(Filtered, {"PRICE_TIER"}, {{"Revenue", each List.Sum([TOTAL_REVENUE]), type number}}),
    Sorted = Table.Sort(Grouped, {{"Revenue", Order.Descending}})
in
    Table.FirstN(Sorted, 1)
