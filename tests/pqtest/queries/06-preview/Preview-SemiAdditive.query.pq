// NON ADDITIVE BY (GA): closing balance by region. Oracle: AMERICA 1700, EUROPE 2300
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Schema{[name = "SV_V2_SEMI_ADDITIVE"]}[Data],
    Grouped = Table.Group(Table.SelectColumns(View, {"REGION_NAME", "CLOSING_BALANCE"}), {"REGION_NAME"}, {{"Value", each List.Sum([CLOSING_BALANCE]), type number}})
in
    [Rows = Table.ToRecords(Table.Sort(Grouped, {"REGION_NAME"})), Description = Value.Metadata(Type.TableColumn(Value.Type(View), "CLOSING_BALANCE"))[Documentation.FieldDescription]?]
