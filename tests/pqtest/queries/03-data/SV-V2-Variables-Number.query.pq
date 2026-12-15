// NUMBER variable through the (parameters) function item: MIN_PRICE = 300000.
// Oracle (base tables): PREMIUM 85937 orders / 28824562037.13, STANDARD 1414063 / 198004744410.33
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    Fn = Schema{[name = "SV_V2_VARIABLES (parameters)"]}[Data],
    View = Fn(null, null, null, 300000),
    Selected = Table.SelectColumns(View, {"PRICE_TIER", "TOTAL_REVENUE", "OPEN_AWARE_COUNT"}),
    Grouped = Table.Group(Selected, {"PRICE_TIER"}, {
        {"Revenue", each List.Sum([TOTAL_REVENUE]), type number},
        {"Orders", each List.Sum([OPEN_AWARE_COUNT]), type number}})
in
    Table.Sort(Grouped, {"PRICE_TIER"})
