// The (parameters) item returns facts next to dimensions: variables are FROM-clause arguments
// in standard SQL, so the 010935 limit of SEMANTIC_VIEW(... FACTS ... DIMENSIONS ...) doesn't
// apply. The sum of the ORDER_PRICE fact per PRICE_TIER matches the TOTAL_REVENUE metric.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Fn = Source{[name = "TPCH_RICH_DB"]}[Data]{[name = "TPCH_RICH_SVS_V2"]}[Data]{[name = "SV_V2_VARIABLES (parameters)"]}[Data],
    Data = Fn(null, null, null, 300000),
    FromFact = Table.Sort(Table.Group(Table.SelectColumns(Data, {"PRICE_TIER", "ORDER_PRICE"}), {"PRICE_TIER"},
        {{"Price", each List.Sum([ORDER_PRICE]), type number}}), {"PRICE_TIER"}),
    FromMetric = Table.Sort(Table.Group(Table.SelectColumns(Data, {"PRICE_TIER", "TOTAL_REVENUE"}), {"PRICE_TIER"},
        {{"Revenue", each List.Sum([TOTAL_REVENUE]), type number}}), {"PRICE_TIER"}),
    Joined = Table.AddColumn(FromFact, "Revenue", each FromMetric{[PRICE_TIER = [PRICE_TIER]]}[Revenue], type number)
in
    [
        Tiers = Text.Combine(FromFact[PRICE_TIER], ","),
        FactMatchesMetric = List.AllTrue(Table.TransformRows(Joined, each Number.Round([Price], 2) = Number.Round([Revenue], 2)))
    ]
