// The (parameters) item: navigation lists it next to the view, it is a function with one
// optional typed parameter per variable, and with no arguments it matches the plain item
// (variable defaults). Also checks a dimension filter plus a metric filter in variables mode.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Schema = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data],
    Items = Table.SelectRows(Table.SelectColumns(Schema, {"name", "ItemKind"}), each Text.StartsWith([name], "SV_V2_REQ") or Text.StartsWith([name], "SV_V2_VAR")),
    Fn = Schema{[name = "SV_V2_VARIABLES (parameters)"]}[Data],
    FnType = Value.Type(Fn),
    Params = Type.FunctionParameters(FnType),
    Totals = (t) => Table.Group(Table.SelectColumns(t, {"MARKET_SEGMENT", "TOTAL_REVENUE"}), {"MARKET_SEGMENT"},
        {{"Revenue", each List.Sum([TOTAL_REVENUE]), type number}}),
    FromFunction = Table.Sort(Totals(Fn()), {"MARKET_SEGMENT"}),
    FromPlain = Table.Sort(Totals(Schema{[name = "SV_V2_VARIABLES"]}[Data]), {"MARKET_SEGMENT"}),
    Filtered = Table.SelectRows(Totals(Fn(null, null, null, 300000)), each [MARKET_SEGMENT] <> "BUILDING" and [Revenue] > 0)
in
    [
        Items = Table.ToRecords(Items),
        ParameterNames = Text.Combine(Record.FieldNames(Params), ","),
        RequiredCount = Type.FunctionRequiredParameters(FnType),
        DefaultsMatchPlainItem = FromFunction = FromPlain,
        Columns = Text.Combine(Table.ColumnNames(Fn()), ","),
        FilteredRows = Table.RowCount(Filtered)
    ]
