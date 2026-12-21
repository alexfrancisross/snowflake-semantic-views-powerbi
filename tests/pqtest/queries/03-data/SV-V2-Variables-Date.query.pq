// DATE variable: CUTOFF_DATE = 1996-06-30. Oracle: HISTORIC 1022639, RECENT 477361
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_VARIABLES (parameters)"]}[Data](#date(1996, 6, 30)),
    Grouped = Table.Group(Table.SelectColumns(View, {"ERA", "OPEN_AWARE_COUNT"}), {"ERA"}, {
        {"Orders", each List.Sum([OPEN_AWARE_COUNT]), type number}})
in
    Table.Sort(Grouped, {"ERA"})
