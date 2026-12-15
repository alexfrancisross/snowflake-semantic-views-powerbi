// SnowflakeSemanticViews.Query runs a SEMANTIC_VIEW() statement as written (no folding).
// Oracle (base tables, INCLUDE_OPEN = FALSE): BUILDING 155320 non-open orders
let
    Result = SnowflakeSemanticViews.Query("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL",
        "-- variables set inline
        SELECT * FROM SEMANTIC_VIEW(TPCH_RICH_DB.TPCH_RICH_SVS_V2.SV_V2_VARIABLES
            DIMENSIONS CUSTOMER.MARKET_SEGMENT METRICS ORDERS.OPEN_AWARE_COUNT
            WHERE MARKET_SEGMENT = 'BUILDING'
            VARIABLES INCLUDE_OPEN => FALSE);"),
    Rejected = try Table.RowCount(SnowflakeSemanticViews.Query("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL",
        "SELECT * FROM TPCH_RICH_DB.TPCH_RICH_TABLES.ORDERS"))
in
    [
        Rows = Table.ToRecords(Result),
        PlainSqlRejected = Rejected[HasError]
    ]
