// Ad-hoc WITH ... AS SEMANTIC VIEW (PrPr) through the passthrough. On accounts without the
// preview Snowflake rejects the syntax (001003); the snapshot records which one this is.
let
    Attempt = try Table.ToRecords(SnowflakeSemanticViews.Query("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL",
        "WITH adhoc AS SEMANTIC VIEW
            TABLES (ORDERS AS TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS PRIMARY KEY (O_ORDERKEY))
            DIMENSIONS (ORDERS.STATUS AS O_ORDERSTATUS)
            METRICS (ORDERS.N AS COUNT(O_ORDERKEY))
        SELECT * FROM SEMANTIC_VIEW(adhoc DIMENSIONS ORDERS.STATUS METRICS ORDERS.N) ORDER BY 1"))
in
    [
        Supported = not Attempt[HasError],
        Rows = Attempt[Value]?,
        SyntaxError = if Attempt[HasError] then Text.Contains(Attempt[Error][Message], "001003") or Text.Contains(Text.Lower(Attempt[Error][Message]), "syntax") else null
    ]
