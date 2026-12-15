"""DESCRIBE SEMANTIC VIEW parser (utils/sv_describe.py)."""

import json
import re

import pytest

from conftest import DESCRIBE_GOLDENS, PQTEST_UNIT
from utils import sv_describe

COLS = ("object_kind", "object_name", "parent_entity", "property", "property_value")


def rows(*tuples):
    return [dict(zip(COLS, t)) for t in tuples]


SAMPLE = rows(
    (None, None, None, "COMMENT", "View comment"),
    ("TABLE", "ORDERS", None, "PRIMARY_KEY", '["O_ORDERKEY"]'),
    ("TABLE", "ORDERS", None, "SYNONYMS", "not json"),
    ("DIMENSION", "STATUS", "ORDERS", "TABLE", "ORDERS"),
    ("DIMENSION", "STATUS", "ORDERS", "COMMENT", "Order status"),
    ("DIMENSION", "STATUS", "ORDERS", "SAMPLE_VALUES", '["F","O","P"]'),
    ("DIMENSION", "STATUS", "ORDERS", "IS_ENUM", "true"),
    ("DIMENSION", "STATUS", "LINEITEM", "TABLE", "LINEITEM"),
    ("DIMENSION", "STATUS", "LINEITEM", "COMMENT", "Line status"),
    ("FACT", "URGENT", "ORDERS", "TABLE", "ORDERS"),
    ("FACT", "URGENT", "ORDERS", "EXPRESSION", "O_ORDERPRIORITY = '1-URGENT'"),
    ("FACT", "URGENT", "ORDERS", "LABELS", '["filter"]'),
    ("DERIVED_METRIC", "RATIO", None, "EXPRESSION", "AVG(COUNT(X) FIXED DIMENSIONS (Y))"),
    ("VARIABLE", "TARGET_YEAR", None, "DATA_TYPE", "NUMBER(38,0)"),
    ("VARIABLE", "MIN_PRICE", None, "DEFAULT_VALUE", "0"),
    ("FUTURE_KIND", "X", None, "SOMETHING", "1"),
)


def test_parses_tables_members_and_variables():
    meta = sv_describe.to_view_meta(SAMPLE)
    assert meta.describe and meta.comment == "View comment"
    orders = next(t for t in meta.tables if t.name == "ORDERS")
    assert orders.pk == ["O_ORDERKEY"]
    assert orders.synonyms == []  # malformed JSON -> empty list
    status = meta.get_member("DIMENSION", "ORDERS", "STATUS")
    assert status.sample_values == ["F", "O", "P"] and status.is_enum
    assert meta.get_member("DIMENSION", "LINEITEM", "STATUS").comment == "Line status"
    assert meta.get_member("FACT", "ORDERS", "URGENT").is_filter
    ratio = meta.get_member("METRIC", "", "RATIO")
    assert ratio.is_derived and ratio.is_lod
    variables = {v.name: v for v in meta.variables}
    assert variables["TARGET_YEAR"].required and not variables["MIN_PRICE"].required
    assert len(meta.extras) == 1


@pytest.mark.parametrize("bad", [None, [], [{"x": 1}], "not rows"])
def test_tolerates_bad_input(bad):
    meta = sv_describe.to_view_meta(bad)
    assert meta.tables == [] and meta.members == {}


def test_upper_case_columns():
    meta = sv_describe.to_view_meta([{k.upper(): v for k, v in r.items()} for r in rows(
        ("TABLE", "T", None, "PRIMARY_KEY", '["K"]'))])
    assert meta.tables[0].pk == ["K"]


def test_description_format():
    meta = sv_describe.to_view_meta(SAMPLE)
    status = meta.get_member("DIMENSION", "ORDERS", "STATUS")
    assert sv_describe.format_member_description("DIMENSION", "ORDERS", None, ["state"], status) == (
        "[Dimension · ORDERS] Order status · Synonyms: state · Values (complete): F, O, P")


def test_description_limits():
    member = sv_describe.from_show_row("DIMENSION", "T", "C", "c", [], [])
    member.sample_values = [str(i) for i in range(1, 16)]
    text = sv_describe.format_member_description("DIMENSION", "T", "c", [], member)
    assert "Values: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, …" in text
    long = sv_describe.format_member_description("METRIC", "T", "x" * 2000)
    assert len(long) == sv_describe.MAX_DESCRIPTION_LENGTH


def test_show_label_makes_filter():
    member = sv_describe.from_show_row("FACT", "ORDERS", "URGENT", "Urgent only", [], ["FILTER"])
    assert sv_describe.format_member_description("FACT", "ORDERS", "Urgent only", [], member).startswith(
        "[Filter · ORDERS]")


def _goldens():
    return sorted(DESCRIBE_GOLDENS.glob("*.json")) if DESCRIBE_GOLDENS.exists() else []


@pytest.mark.skipif(not _goldens(), reason="DESCRIBE goldens are only on the dev branch")
@pytest.mark.parametrize("golden", _goldens(), ids=lambda p: p.stem)
def test_matches_connector_descriptions(golden):
    """The Python and M parsers must format identical descriptions and view summaries."""
    snapshot = PQTEST_UNIT / f"TestDescribe-{golden.stem}.query.pqout"
    if not snapshot.exists():
        pytest.skip(f"no connector snapshot for {golden.stem}")
    meta = sv_describe.to_view_meta(json.loads(golden.read_text()))
    expected = re.findall(r'Description = "((?:[^"]|"")*)"', snapshot.read_text(encoding="utf-8"))
    actual = [
        sv_describe.format_member_description(m.kind, m.table, m.comment, [], m)
        for _, m in sorted(meta.members.items())
    ]
    assert actual == [e.replace('""', '"') for e in expected]
    summary = re.search(r'Summary = "((?:[^"]|"")*)"', snapshot.read_text(encoding="utf-8"))
    assert sv_describe.format_view_summary(meta) == (summary.group(1).replace('""', '"') if summary else None)
