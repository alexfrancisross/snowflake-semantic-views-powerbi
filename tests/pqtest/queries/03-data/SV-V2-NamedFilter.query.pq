// Named filter URGENT_ONLY (LABELS = (FILTER)) applied the way Power BI applies a boolean
// slicer/filter: a bare column reference. Folds to WHERE "URGENT_ONLY" = TRUE.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    View = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data]{[name = "SV_V2_ORDERS"]}[Data],
    Filtered = Table.SelectRows(Table.SelectColumns(View, {"REGION_NAME", "ORDER_COUNT", "URGENT_ONLY", "IS_OPEN"}), each [URGENT_ONLY]),
    Grouped = Table.Group(Filtered, {"REGION_NAME"}, {{"Orders", each List.Sum([ORDER_COUNT]), type number}})
in
    Table.Sort(Grouped, {"REGION_NAME"})
