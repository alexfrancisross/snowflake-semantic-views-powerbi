// Onboards SV_SUPPLY_CHAIN - a genuine M:M relationship via the PARTSUPP
// bridge table (6 tables, 5 relationships). This exercises a dimension/metric
// combination from the PART/PARTSUPP side of the bridge through the
// connector's live SQL generation. (A true many-to-many relationship is in
// 06-preview/SV-V2-ManyToMany.)
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Db = Source{[name = "TPCH_RICH_DB"]}[Data],
    Sch = Db{[name = "TPCH_RICH_SVS"]}[Data],
    View = Sch{[name = "SV_SUPPLY_CHAIN"]}[Data],
    Picked = Table.SelectColumns(View, {"BRAND", "TOTAL_SUPPLY_COST", "TOTAL_AVAIL_QTY"}),
    Sorted = Table.Sort(Picked, {{"BRAND", Order.Ascending}}),
    // Round to cents: the driver returns NUMBER(p,2) sums as doubles, whose last digits vary.
    Rounded = Table.TransformColumns(Sorted, {{"TOTAL_SUPPLY_COST", each Number.Round(_, 2), type number}})
in
    Rounded
