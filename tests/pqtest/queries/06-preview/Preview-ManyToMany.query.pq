// Direct many-to-many (PuPr). Oracle: AUTOMOBILE 150, BUILDING 200, FURNITURE 400, HOUSEHOLD 400, MACHINERY 510
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_MANY_TO_MANY"]}[Data],
    Grouped = Table.Group(Table.SelectColumns(View, {"MARKET_SEGMENT", "TARGET_TOTAL"}), {"MARKET_SEGMENT"}, {{"Value", each List.Sum([TARGET_TOTAL]), type number}})
in
    [Rows = Table.ToRecords(Table.Sort(Grouped, {"MARKET_SEGMENT"})), Description = Value.Metadata(Type.TableColumn(Value.Type(View), "TARGET_TOTAL"))[Documentation.FieldDescription]?]
