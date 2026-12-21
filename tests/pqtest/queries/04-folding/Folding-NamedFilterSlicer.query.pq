// Run with -foff: a slicer on a boolean column, in the shape Power BI Desktop sends it
// (prefixed columns, Value.NullableEquals(Int64.From(...), 1)), must fold to WHERE "URGENT_ONLY" = TRUE.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    View = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data]{[name = "SV_V2_ORDERS"]}[Data],
    Prefixed = Table.PrefixColumns(View, "t0"),
    Filtered = Table.SelectRows(Prefixed, (r) => Value.NullableEquals(Int64.From(r[t0.URGENT_ONLY]), 1)),
    Grouped = Table.Group(Filtered, {"t0.REGION_NAME"}, {{"c8", (g) => List.First(g[t0.REGION_NAME])}, {"Orders", (g) => List.Sum(g[t0.ORDER_COUNT])}}),
    Selected = Table.SelectColumns(Grouped, {"c8", "Orders"})
in
    Table.Sort(Selected, {"c8"})
