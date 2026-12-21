// VARCHAR variable: FOCUS_SEGMENT = 'MACHINERY'. Oracle: TRUE 298980, FALSE 1201020
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_VARIABLES (parameters)"]}[Data](null, "MACHINERY"),
    Grouped = Table.Group(Table.SelectColumns(View, {"IS_FOCUS_SEGMENT", "OPEN_AWARE_COUNT"}), {"IS_FOCUS_SEGMENT"}, {
        {"Orders", each List.Sum([OPEN_AWARE_COUNT]), type number}})
in
    Table.Sort(Grouped, {"IS_FOCUS_SEGMENT"})
