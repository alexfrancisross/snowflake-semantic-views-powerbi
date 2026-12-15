// Required variable set through the (parameters) item: TARGET_YEAR = 1997.
// Oracle: F 0, O 34373633413.04, P 0
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_REQUIRED_VAR (parameters)"]}[Data](1997),
    Grouped = Table.Group(Table.SelectColumns(View, {"ORDER_STATUS", "YEAR_REVENUE"}), {"ORDER_STATUS"}, {
        {"Revenue", each List.Sum([YEAR_REVENUE]), type number}})
in
    Table.Sort(Grouped, {"ORDER_STATUS"})
