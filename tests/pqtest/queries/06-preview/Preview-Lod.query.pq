// LOD FIXED DIMENSIONS (PrPr): orders per customer averaged by segment. Oracle: AVG of per-customer order counts
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_LOD"]}[Data],
    Grouped = Table.Group(Table.SelectColumns(View, {"MARKET_SEGMENT", "AVG_ORDERS_PER_CUSTOMER"}), {"MARKET_SEGMENT"}, {{"Value", each List.Sum([AVG_ORDERS_PER_CUSTOMER]), type number}})
in
    [Rows = Table.ToRecords(Table.Sort(Grouped, {"MARKET_SEGMENT"})), Description = Value.Metadata(Type.TableColumn(Value.Type(View), "AVG_ORDERS_PER_CUSTOMER"))[Documentation.FieldDescription]?]
