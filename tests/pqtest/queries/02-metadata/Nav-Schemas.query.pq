// Second navigation level: schemas of the fixture database. Only the TPCH_RICH_* fixture
// schemas are compared - the shared test database also holds other projects' schemas.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Db = Source{[name = "TPCH_RICH_DB"]}[Data],
    Fixtures = Table.SelectRows(Db, each Text.StartsWith([name], "TPCH_RICH_")),
    Projected = Table.SelectColumns(Fixtures, {"name", "ItemKind", "IsLeaf"})
in
    Table.Sort(Projected, {{"name", Order.Ascending}})
