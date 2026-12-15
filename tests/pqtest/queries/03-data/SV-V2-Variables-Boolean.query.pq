// BOOLEAN variable: INCLUDE_OPEN = FALSE drops open orders from OPEN_AWARE_COUNT.
// Oracle: AUTOMOBILE 152717, BUILDING 155320, FURNITURE 153138, HOUSEHOLD 153381, MACHINERY 153400
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_VARIABLES (parameters)"]}[Data](null, null, false),
    Grouped = Table.Group(Table.SelectColumns(View, {"MARKET_SEGMENT", "OPEN_AWARE_COUNT"}), {"MARKET_SEGMENT"}, {
        {"Orders", each List.Sum([OPEN_AWARE_COUNT]), type number}})
in
    Table.Sort(Grouped, {"MARKET_SEGMENT"})
