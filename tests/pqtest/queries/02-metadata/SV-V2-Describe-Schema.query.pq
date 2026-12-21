// Column descriptions built from DESCRIBE SEMANTIC VIEW (comments, synonyms, filter
// labels, derived metrics) on the table type, plus the view summary. Proves ADBC returns
// DESCRIBE rows the parser understands.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Db = Source{[name = "TPCH_RICH_DB"]}[Data],
    Sch = Db{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Sch{[name = "SV_V2_ORDERS"]}[Data],
    ViewType = Value.Type(View),
    Fields = Type.RecordFields(Type.TableRow(ViewType)),
    Columns = List.Transform(List.Sort(Record.FieldNames(Fields)), (name) => [
        Name = name,
        Description = Value.Metadata(Record.Field(Fields, name)[Type])[Documentation.FieldDescription]?
    ])
in
    [
        Summary = Value.Metadata(ViewType)[Documentation.LongDescription]?,
        Columns = Table.FromRecords(Columns)
    ]
