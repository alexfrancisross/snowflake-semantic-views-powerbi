// Plain aggregates Power BI applies to dimensions and facts (slicer MIN/MAX of a year,
// SUM/AVERAGE of a fact, DISTINCTCOUNT of a dimension) fold to the matching SQL aggregate
// next to AGG(metric), instead of being replaced by a metric.
let
    Source = SnowflakeSemanticViews.Contents("cs83279.eu-west-2.aws.snowflakecomputing.com", "XSMALL"),
    Db = Source{[name = "TPCH_RICH_DB"]}[Data],
    Sch = Db{[name = "TPCH_RICH_SVS_V2"]}[Data],
    View = Sch{[name = "SV_V2_ORDERS"]}[Data],
    Grouped = Table.Group(View, {"REGION_NAME"}, {
        {"FirstYear", each List.Min([ORDER_YEAR]), Int64.Type},
        {"LastYear", each List.Max([ORDER_YEAR]), Int64.Type},
        {"Statuses", each List.Count(List.Distinct([ORDER_STATUS])), Int64.Type},
        {"PriceSum", each List.Sum([ORDER_PRICE]), type number},
        {"PriceAvg", each List.Average([ORDER_PRICE]), type number},
        {"Revenue", each List.Sum([TOTAL_REVENUE]), type number}
    }),
    Rounded = Table.TransformColumns(Grouped, {
        {"PriceSum", each Number.Round(_, 2), type number},
        {"PriceAvg", each Number.Round(_, 2), type number},
        {"Revenue", each Number.Round(_, 2), type number}
    })
in
    Table.Sort(Rounded, {{"REGION_NAME", Order.Ascending}})
