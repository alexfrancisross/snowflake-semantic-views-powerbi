// Materialized view with MAX_STALENESS and a user-defined materialization (PrPr). Oracle: SUM(O_TOTALPRICE) by segment
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_MATERIALIZED"]}[Data],
    Grouped = Table.Group(Table.SelectColumns(View, {"MARKET_SEGMENT", "TOTAL_REVENUE"}), {"MARKET_SEGMENT"}, {{"Value", each List.Sum([TOTAL_REVENUE]), type number}})
in
    [Rows = Table.ToRecords(Table.Sort(Grouped, {"MARKET_SEGMENT"})), Description = Value.Metadata(Type.TableColumn(Value.Type(View), "TOTAL_REVENUE"))[Documentation.FieldDescription]?]
