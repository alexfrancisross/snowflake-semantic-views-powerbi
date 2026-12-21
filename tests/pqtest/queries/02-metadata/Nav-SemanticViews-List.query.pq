// Leaf navigation level: all 17 semantic views in TPCH_RICH_SVS, with the
// enabled/disabled state (standard tables are disabled since v3.0). Only the SV_* fixture
// views are compared - other semantic views in the shared schema are ignored.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Db = Source{[name = "TPCH_RICH_DB"]}[Data],
    Sch = Db{[name = "TPCH_RICH_SVS"]}[Data],
    Fixtures = Table.SelectRows(Sch, each Text.StartsWith([name], "SV_")),
    Projected = Table.SelectColumns(Fixtures, {"name", "ItemKind", "IsLeaf"})
in
    Table.Sort(Projected, {{"name", Order.Ascending}})
