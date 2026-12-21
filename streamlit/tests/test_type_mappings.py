"""Snowflake to Power BI data types: NUMBER scale decides Fixed decimal or double."""

import pytest

from utils.metadata_fetcher import ColumnMetadata
from utils.type_mappings import snowflake_to_pbi_type
from utils import tmdl_generator


@pytest.mark.parametrize("snowflake_type, expected", [
    ("NUMBER(38,0)", "decimal"),
    ("NUMBER(12,2)", "decimal"),
    ("NUMBER(18,4)", "decimal"),
    ("NUMBER(36,6)", "double"),      # Fixed decimal would round to 4 places (DAX query 28)
    ("DECIMAL(10, 8)", "double"),
    ("NUMBER", "decimal"),
    ("FLOAT", "double"),
    ("INTEGER", "int64"),
    ("VARCHAR(100)", "string"),
    ("", "string"),
])
def test_snowflake_to_pbi_type(snowflake_type, expected):
    assert snowflake_to_pbi_type(snowflake_type) == expected


def test_tmdl_keeps_six_decimal_metric():
    col = ColumnMetadata(name="AVG_ORDERS_PER_CUSTOMER", data_type="NUMBER(36,6)", kind="METRIC")
    assert "dataType: double" in tmdl_generator.generate_column_tmdl(col)
