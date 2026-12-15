// A required variable left empty fails before the query runs, with a message naming it
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_REQUIRED_VAR (parameters)"]}[Data](),
    Attempt = try Table.RowCount(Table.SelectColumns(View, {"ORDER_STATUS", "YEAR_REVENUE"}))
in
    [HasError = Attempt[HasError], Message = Attempt[Error][Message]?]
