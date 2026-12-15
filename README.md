# Snowflake Semantic Views Connector

A Power BI custom connector that brings Snowflake Semantic Views directly into your reports with full DirectQuery support. Query your semantic layer in real-time without data extracts or imports.

This connector was built to bridge the gap between Snowflake's semantic layer and Power BI's visualization capabilities. It translates Power BI's queries into standard SQL that Snowflake's semantic layer understands, so you can focus on building reports rather than writing SQL.

## Table of Contents

- [How It Works](#how-it-works)
- [What's Included](#whats-included)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Using the Connector](#using-the-connector)
- [Building the Connector from Source](#building-the-connector-from-source)
- [Testing](#testing)
- [PBIT Generator App](#pbit-generator-app)
- [Sample Data](#sample-data)
- [Known Limitations](#known-limitations)
- [Troubleshooting](#troubleshooting)
- [Version](#version)
- [License](#license)

## How It Works

```
┌─────────────────────┐     ┌──────────────────────┐     ┌─────────────────────┐
│                     │     │                      │     │                     │
│   Power BI Desktop  │─────│   Custom Connector   │─────│     Snowflake       │
│                     │     │   (.mez file)        │     │                     │
│   - DirectQuery     │     │                      │     │   - Semantic Views  │
│   - Drag & drop     │     │   - Translates to    │     │   - DIMENSIONS      │
│   - Visualizations  │     │     standard SQL     │     │   - METRICS         │
│                     │     │   - Handles AGG()    │     │   - FACTS           │
│                     │     │   - Auth management  │     │                     │
└─────────────────────┘     └──────────────────────┘     └─────────────────────┘
```



The connector generates standard SQL queries against your semantic views. When you drag a metric onto a report, Power BI asks for aggregated data. The connector translates this into a query like:

```sql
SELECT "Region", "Product_Category", AGG("Total_Sales"), AGG("Order_Count")
FROM MY_DATABASE.MY_SCHEMA.SALES_SEMANTIC_VIEW
WHERE "Region" = 'North America'
GROUP BY "Region", "Product_Category"
ORDER BY "Region"
LIMIT 1000
```

![Snowflake query history showing the generated SQL](img/snowflake-query-history.png)
**The connector generates standard SQL queries visible in Snowflake's query history**

![A DirectQuery report powered by Snowflake Semantic Views](img/directquery-report.png)
**A DirectQuery report powered by Snowflake Semantic Views**

Semantic views support standard SQL clauses including SELECT, WHERE, GROUP BY, ORDER BY, and LIMIT. The key difference is that metrics must be wrapped in the [`AGG()` function](https://docs.snowflake.com/en/user-guide/views-semantic/querying), which tells Snowflake to apply the metric's predefined aggregation logic. Dimensions and facts are selected normally without AGG().

This means you get all the flexibility of SQL—filtering, sorting, grouping, pagination—while the semantic layer ensures consistent metric calculations across all your reports.

## What's Included

```
root/
├── connector/
│   ├── src/                                # Readable M source for the connector
│   ├── installer/                          # WiX MSI installer project (Product.wxs, installer.wixproj)
│   ├── build.ps1                           # Rebuilds SnowflakeSemanticViews.mez from src/
│   ├── SnowflakeSemanticViews.mez          # Power BI custom connector
│   └── SnowflakeSemanticViewsConnector.msi # Windows installer
├── img/                                    # Screenshots used in this README
├── streamlit/                              # PBIT Generator web application (readable source)
│   ├── pages/                              # App step pages (review, model, generate)
│   ├── components/                         # UI components (tree navigator, column selector)
│   ├── utils/                              # Core logic (metadata fetch, SQL/M generation, validation)
│   ├── templates/                          # PBIT template assets
│   ├── assets/                             # Bundled connector .mez/.msi served by the app
│   ├── deploy.py, deploy_config.yaml,      # Streamlit-in-Snowflake deployment
│   │   snowflake.yml
│   └── streamlit_antd_components/          # Vendored UI widget library
├── tpch_sample_data/                       # Sample Snowflake scripts for testing
├── pyproject.toml                          # Ruff lint config
├── CHANGELOG.md
└── LICENSE
```

## Features

- **DirectQuery Support** - Query Snowflake in real-time. No scheduled refreshes, no stale data.
- **Full Semantic Views Support** - Works with DIMENSIONS, METRICS, and FACTS as defined in your semantic layer.
- **Semantic Metadata** - Comments, synonyms and sample values from `DESCRIBE SEMANTIC VIEW` appear as field descriptions; named filters (`LABELS = (FILTER)`) work as boolean columns.
- **Variables** - Set semantic view variables from Power Query or a slicer through the `(parameters)` navigator item.
- **Multiple Authentication Methods** - OAuth, username/password, and key-pair authentication.
- **Enterprise-Ready Installer** - MSI package for IT-managed deployments with silent install support.
- **PBIT Generator** - Companion Streamlit app that creates ready-to-use Power BI template files.

## Requirements

- Power BI Desktop (January 2024 or later recommended)
- Snowflake account with [Semantic Views](https://docs.snowflake.com/en/user-guide/views-semantic/overview) and standard SQL support enabled ([Enterprise Edition](https://docs.snowflake.com/en/user-guide/intro-editions) or higher)
- Appropriate Snowflake role with SELECT permissions on your semantic views

## Installation

### Option 1: MSI Installer (Recommended)

The installer handles everything automatically:

1. Close Power BI Desktop if it's running
2. Run `connector/SnowflakeSemanticViewsConnector.msi`
3. Follow the installation prompts
4. Restart Power BI Desktop

For silent installation (useful for enterprise deployment):
```
msiexec /i SnowflakeSemanticViewsConnector.msi /qn
```

### Option 2: Manual Installation

If you prefer manual installation or need to install on a non-standard path:

1. Copy `connector/SnowflakeSemanticViews.mez` to your Custom Connectors folder:
   - Windows: `C:\Users\<username>\Documents\Power BI Desktop\Custom Connectors\`
   - Create the folder if it doesn't exist
2. Restart Power BI Desktop
3. Go to File > Options > Security > Data Extensions
4. Select "Allow any extension to load without validation" (or add to your [trusted extensions](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-connector-extensibility))

## Using the Connector

1. In Power BI Desktop, click **Get Data**
2. Search for "Snowflake Semantic Views"

![Finding the connector in Power BI](img/get-data-connector.png)

3. Enter your Snowflake server URL (e.g., `xy12345.snowflakecomputing.com`)
4. Enter your warehouse name
5. Choose your authentication method and provide credentials
6. Navigate to your database > schema > semantic view

![Navigating to your semantic views](img/navigator-data-preview.png)

7. Select the semantic view and click **Load** or **Transform Data**

The connector automatically detects dimensions, metrics, and facts from your semantic view metadata. Just drag fields onto your report and the connector handles the SQL translation behind the scenes.

### Semantic view variables

A semantic view that declares `VARIABLES` gets a second navigator item, **`<view> (parameters)`**. It is a function with one optional parameter per variable, typed from the variable's data type (NUMBER → number, DATE → date, BOOLEAN → true/false, anything else → text):

```m
SV = Source{[name = "MY_DB"]}[Data]{[name = "MY_SCHEMA"]}[Data],
Orders = SV{[name = "SV_ORDERS (parameters)"]}[Data](#date(1996, 6, 30), null, null, 300000)
```

- Parameters are listed in the order of `SHOW SEMANTIC VARIABLES` (alphabetical). Leave a parameter empty (`null`) to use the variable's default.
- A variable with no default must be set; otherwise the query fails before it reaches Snowflake with a message naming the variable.
- To set a variable from a slicer, create a Power Query parameter, pass it to the function, and [bind it to a field](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-dynamic-m-query-parameters) (dynamic M parameter).
- The plain `<view>` item is unchanged and always uses the defaults, so existing reports keep working.
- The `(parameters)` item lists dimensions and metrics only: Snowflake's `SEMANTIC_VIEW()` clause, which is the only place variables can be set, can't return facts next to them. Distinct counts, row counts and other aggregates of dimensions aren't available on this item either; use the view's metrics.

## Building the Connector from Source

The `.mez` file shipped in `connector/` is a ZIP archive built from the
readable M source in `connector/src/`. To rebuild it after making
changes:

```powershell
cd connector
.\build.ps1
```

This regenerates `connector/SnowflakeSemanticViews.mez`. Copy the
result to your Custom Connectors folder (see
[Manual Installation](#option-2-manual-installation)) to test changes
in Power BI Desktop.

The connector also ships a lightweight self-test you can run from the
Power Query SDK evaluation pane without a Power BI Desktop session:
`SnowflakeSemanticViews.RunUnitTests()` returns a table of
`{TestName, Expected, Actual, Pass}` covering server URL parsing
(org-account, legacy locator, PrivateLink) and duplicate column-name
resolution.

## Testing

A comprehensive, manually-run test suite (PQTest, a live Python integration
suite, and a DAX Studio query pack) lives under `tests/` and runs against a
live Snowflake account. See [tests/README.md](tests/README.md) for setup and
run instructions.

## PBIT Generator App

The `streamlit/` folder contains a companion web application that simplifies creating Power BI reports from Snowflake Semantic Views.

**What it does:**
- Connects to your Snowflake account and discovers available semantic views
- Lets you select which columns to include in your report
- Generates a ready-to-use PBIT (Power BI Template) file
- Handles the connector configuration automatically

### Workflow Overview

![Step 1: Review Selected Objects](img/pbit-step1-review.png)
**Step 1: Review selected semantic views and their column metadata**

![Step 2: Design Data Model](img/pbit-step2-model.png)
**Step 2: Design the data model and resolve relationship paths**

![Step 3: Generate Output](img/pbit-step3-generate.png)
**Step 3: Generate and download the PBIT file**

### Option 1: Run Locally

For development or personal use, you can run the app on your local machine.

**Requirements:**
- Python 3.11 or higher (required for compatibility)
- pip package manager

**Steps:**
```bash
cd streamlit
pip install -r requirements.txt
streamlit run streamlit_app.py
```

The app will open in your browser at `http://localhost:8501`. If no `~/.snowflake/connections.toml` connection is found, the app shows a connection form (password, key-pair file, or browser/SSO authentication) instead of failing to start.

### Option 2: Deploy to Streamlit in Snowflake

For team or enterprise use, deploy the app directly to Snowflake where it runs securely within your Snowflake account.

**Benefits:**
- No credentials to manage (uses Snowflake's built-in authentication)
- Accessible to anyone with Snowflake access
- Runs within your Snowflake security perimeter

**Deployment Steps:**

1. Create a connections file from the template:
   ```bash
   cd streamlit
   cp deploy_connections.toml.example deploy_connections.toml
   ```

2. Edit `deploy_connections.toml` with your Snowflake account details:
   ```toml
   [default]
   account = "your-account"
   user = "your-username"
   authenticator = "externalbrowser"
   ```

3. Run the deployment script:
   ```bash
   python deploy.py --config deploy_config.yaml
   ```

4. Access the app through Snowsight under **Streamlit** in the left navigation.

**Note:** Deploying to Streamlit in Snowflake requires appropriate privileges (CREATE STREAMLIT on the target schema).

## Sample Data

The `tpch_sample_data/` folder contains SQL scripts to set up a test environment in Snowflake using the TPC-H benchmark data. These scripts create:

- Base tables with sample data
- Analytical views for common patterns
- Semantic views demonstrating various configurations
- Edge-case semantic views for regression testing (mismatched logical/physical names, SQL-defined inline tables, mixed-case quoted identifiers)

Run the scripts in order (01, 02, 03, 04) to create a complete test environment.

## Known Limitations

### Preview Errors for Complex Semantic Views

Some semantic views may display errors in Power BI's Navigator preview pane or Power Query Editor. This is expected behavior and does not prevent the view from working.

![Preview error in Navigator](img/preview-error-navigator.png)
**Example: Preview error when selecting a complex semantic view**

**Why this happens:**

When Power BI previews a semantic view, it attempts to query all columns at once (`SELECT *`). Snowflake Semantic Views enforce relationship constraints—dimensions and metrics must have compatible granularity and join paths. Complex views with multiple entity relationships may have column combinations that cannot be queried together in a single statement.

For example, a semantic view might define:
- Metrics from LINEITEM (fine grain)
- Metrics from PARTSUPP (different grain)
- Dimensions from both SUPPLIER and PART paths

While each column works individually, selecting all columns simultaneously violates Snowflake's granularity rules, causing a preview error.

**The workaround:**

1. In the Navigator, click **Load** instead of previewing
2. In the data model, select only the columns you need for your report
3. Power BI will generate proper queries for your specific column selections

**Sample views with preview limitations:**

From the `tpch_sample_data/` scripts, these views may show preview errors:
- `SV_SUPPLY_CHAIN` - M:M bridge table creates granularity conflicts
- `SV_LINEITEM_DETAIL` - 7-table join with mixed entity granularity

These views work correctly in DirectQuery when you select compatible column combinations (e.g., dimensions from one path with their related metrics).

### TOPN Over a Grouped/Aggregated Result Does Not Fold

A DAX query that groups by dimensions (`SUMMARIZECOLUMNS`) and then takes the
top N rows of that grouped result (`TOPN`) will not fold the sort/limit into
the SQL sent to Snowflake. Analysis Services' DirectQuery engine pulls back
the entire grouped result set and performs the sort and TOPN locally, rather
than pushing a `GROUP BY ... ORDER BY ... LIMIT` in a single query.

This is a limitation of Analysis Services' own DirectQuery fold negotiation
for this query shape (confirmed by comparing the SQL Snowflake actually
received, via `QUERY_HISTORY`, before and after experimentally declaring the
`Table.Group` DirectQuery capability - the generated SQL was byte-identical
either way, and the connector's `Table.Sort`/`Table.FirstN` handlers are
never invoked for this shape at all). It is not specific to this connector -
the same behavior is documented for other DirectQuery sources when TOPN
follows a grouping step.

**Symptom:** on a high-cardinality grouping (e.g. grouping by two dimensions
with many distinct combinations), this can hit Analysis Services' 1,000,000-row
external-query cap:

> The resultset of a query to external data source has exceeded the maximum
> allowed size of '1000000' rows.

**The workaround:**

- Filter the grouped dimensions down (e.g. a date range) before applying
  TOPN, so the ungrouped-then-locally-sorted result stays under the cap.
- Where possible, sort/limit on a pre-aggregated table or view (one row per
  group already) instead of grouping and limiting in the same query - this
  folds correctly, since no `Table.Group` step is involved.

### COUNTROWS Reflects the Semantic View's Grain, Not Underlying Fact Counts

Many semantic views are pre-aggregated to a specific dimension grain - for
example, `SV_REGIONAL_SALES` has exactly one row per region, and
`SV_CUSTOMER_ORDERS` has exactly one row per customer. `COUNTROWS(<view>)`
counts rows of the view at whatever grain the query groups by. If that grain
matches the view's own pre-aggregation grain, the result is trivially `1`
for every group:

```
EVALUATE
SUMMARIZECOLUMNS(
    SV_REGIONAL_SALES[REGION_NAME],
    "Row Count", COUNTROWS(SV_REGIONAL_SALES)
)
```

returns `1` for every region - not a bug, but a likely surprise if you
expected an order/transaction count. The same pattern holds for
`SV_CUSTOMER_ORDERS` grouped by `CUSTOMER_NAME`: `COUNTROWS` returns `1` for
every customer, including customers with no orders (where the revenue
measure is blank).

**The workaround:** use the view's own count-type measure column (e.g.
`SUM(ORDER_COUNT)`) instead of `COUNTROWS()` when you need a true
underlying fact count. You can cross-check that sum against a grand-total
`ROW()` query with no dimensions to confirm it adds up correctly.

### Power BI Service and Gateway Configuration

Custom connectors require a specific workflow to work with [Power BI Service and the on-premises data gateway](https://learn.microsoft.com/en-us/power-bi/connect-data/service-gateway-onprem). You cannot create standalone gateway connections—instead, you must publish from Power BI Desktop first.

#### Prerequisites

- On-premises data gateway installed and configured
- Gateway has the `.mez` file in its Custom Connectors folder
- Gateway service restarted after adding the connector

#### Step 1: Verify Gateway Has Connector Loaded

Open the On-premises data gateway app and go to **Connectors**. Verify "SnowflakeSemanticViews" appears in the list.

![Gateway showing connector loaded](img/gateway-step-1-connector-loaded.png)

#### Step 2: Publish Report from Power BI Desktop

After creating your report in Power BI Desktop, click **Publish**. You'll see a "disconnected" message—this is expected.

![Published but disconnected dialog](img/gateway-step-2-publish-disconnected.png)

#### Step 3: Open Dataset Settings

In Power BI Service, navigate to your workspace, find the dataset, and open **Settings**. Under Gateway connection, you'll see "Not configured correctly".

![Dataset settings showing not configured](img/gateway-step-3-dataset-settings.png)

Click **Manually add to gateway** to create the connection.

#### Step 4: Configure Gateway Connection

In the Manage Connections page, configure your authentication. The connector supports UsernamePassword and KeyPair authentication for gateway connections.

![Adding gateway connection](img/gateway-step-4-add-connection.png)

Click **Create** to save the connection.

#### Step 5: Verify Connection

Return to your dataset settings. The gateway connection should now show as configured. The dataset will refresh successfully.

![Dataset connected successfully](img/gateway-step-5-dataset-connected.png)

#### Step 6: Use Report in Power BI Service

Your DirectQuery report now works in Power BI Service, querying Snowflake in real-time through the gateway.

![Working report in Power BI Service](img/gateway-step-6-report-working.png)

#### Step 7: Analyze in Excel (Optional)

You can also use "Analyze in Excel" to create PivotTables connected to your semantic view data.

![Analyze in Excel with PivotTable](img/gateway-step-7-analyze-excel.png)

#### Troubleshooting Gateway Issues

- **Connector not appearing:** Ensure `.mez` file is in gateway's Custom Connectors folder and restart gateway service
- **"Not configured correctly":** Click "Manually add to gateway" to create the connection
- **Authentication errors:** Verify credentials work in Power BI Desktop first
- **KeyPair auth:** Upload the private key file in the connection configuration

## Troubleshooting

**Connector doesn't appear in Get Data**
- Ensure the .mez file is in the correct Custom Connectors folder
- Check that you've enabled custom connector loading in Power BI options
- Restart Power BI Desktop after installation

**Authentication errors**
- Verify your Snowflake credentials work in Snowsight or another client
- For OAuth, ensure your Snowflake account has OAuth configured
- Check that your role has access to the warehouse specified

**"Semantic view not found" errors**
- Confirm the semantic view exists and you have SELECT permissions
- Check that you're using the correct database and schema names
- Semantic Views require Snowflake Enterprise Edition or higher

**DirectQuery performance issues**
- Ensure your Snowflake warehouse is appropriately sized
- Check for complex calculations that might not fold to Snowflake
- Consider using aggregations in your semantic view definitions

**Data type mismatches**
- The connector maps Snowflake types to Power BI types automatically
- Some edge cases (like VARIANT or OBJECT types) may need manual handling
- Check the Snowflake query history if you see unexpected results

## Version

3.4.0

See [CHANGELOG.md](CHANGELOG.md) for release history.

## License

MIT License. See [LICENSE](LICENSE).

Copyright (c) 2026 Alex Ross

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
