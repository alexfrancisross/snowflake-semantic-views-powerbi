"""
DESCRIBE SEMANTIC VIEW parser shared by the PBIT/TMDL generators.

Python port of connector/src/DescribeParser.pqm: the connector and the generated
Power BI models show the same descriptions, synonyms and filter labels. Keep the two
in step; streamlit/tests/test_sv_describe.py checks the formatted descriptions
against the connector's PQTest snapshots when they're available.

DESCRIBE returns one row per property:
    (object_kind, object_name, parent_entity, property, property_value)
Parsing is tolerant: malformed JSON becomes an empty list, unknown kinds go to
`extras`, and nothing raises.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

MAX_DESCRIPTION_LENGTH = 1000
MAX_SAMPLE_VALUES = 10
SEPARATOR = " · "

KNOWN_KINDS = {
    "TABLE", "CONSTRAINT", "RELATIONSHIP", "DIMENSION", "FACT", "METRIC",
    "DERIVED_METRIC", "VARIABLE", "IMPORT",
}
MEMBER_KINDS = {"DIMENSION", "FACT", "METRIC", "DERIVED_METRIC"}


@dataclass
class Member:
    kind: str  # DIMENSION, FACT or METRIC (derived metrics are METRIC with table "")
    table: str
    name: str
    is_derived: bool = False
    data_type: str | None = None
    expression: str | None = None
    comment: str | None = None
    synonyms: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    is_filter: bool = False
    sample_values: list[Any] = field(default_factory=list)
    is_enum: bool = False
    access: str = "PUBLIC"
    non_additive_by: list[Any] = field(default_factory=list)
    using_relationships: list[Any] = field(default_factory=list)
    is_lod: bool = False
    imported_from: str | None = None


@dataclass
class LogicalTable:
    name: str
    base_table: str
    pk: list[str] = field(default_factory=list)
    unique_keys: list[Any] = field(default_factory=list)
    synonyms: list[str] = field(default_factory=list)
    comment: str | None = None
    imported_from: str | None = None


@dataclass
class Relationship:
    name: str
    table: str | None
    fk: list[Any]
    ref_table: str | None
    ref_key: list[Any]
    kind: str  # "EQUI" or "RANGE"


@dataclass
class Variable:
    name: str
    data_type: str | None
    default: str | None
    comment: str | None

    @property
    def required(self) -> bool:
        return self.default is None


@dataclass
class ViewMeta:
    describe: bool = False
    comment: str | None = None
    execute_as: str | None = None
    max_staleness: str | None = None
    tables: list[LogicalTable] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)
    members: dict[str, Member] = field(default_factory=dict)
    variables: list[Variable] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)  # qualified view names
    extras: list[dict] = field(default_factory=list)

    @property
    def filters(self) -> list[Member]:
        return [m for m in self.members.values() if m.is_filter]

    def get_member(self, kind: str, table: str | None, name: str | None) -> Member | None:
        if name is None:
            return None
        return self.members.get(member_key(kind, table, name))


def member_key(kind: str, table: str | None, name: str | None) -> str:
    """'KIND|TABLE|NAME'; derived metrics have no table, matching SHOW's empty table_name."""
    return f"{kind}|{table or ''}|{name or ''}"


def parse_json_list(value: Any) -> list:
    """JSON array text -> list. A scalar becomes a one-item list; None or bad JSON -> []."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    try:
        parsed = json.loads(str(value))
    except (ValueError, TypeError):
        return []
    if parsed is None:
        return []
    return parsed if isinstance(parsed, list) else [parsed]


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return value is not None and str(value).strip().lower() == "true"


def _row_get(row: Any, key: str) -> Any:
    """Read a DESCRIBE column from a dict or Snowpark Row, in either case."""
    if isinstance(row, dict):
        lowered = {str(k).lower(): v for k, v in row.items()}
        return lowered.get(key)
    try:
        data = row.as_dict()
    except AttributeError:
        return None
    return {str(k).lower(): v for k, v in data.items()}.get(key)


def to_view_meta(rows: list[Any] | None) -> ViewMeta:
    """Parse DESCRIBE rows. Never raises; a failure gives an empty ViewMeta."""
    if rows is None:
        return ViewMeta()
    try:
        return _to_view_meta(rows)
    except Exception:  # noqa: BLE001 - DESCRIBE only enriches, so never fail the caller
        return ViewMeta()


def _to_view_meta(rows: list[Any]) -> ViewMeta:
    objects: dict[tuple, dict[str, Any]] = {}
    for row in rows:
        key = (_row_get(row, "object_kind"), _row_get(row, "object_name"), _row_get(row, "parent_entity"))
        props = objects.setdefault(key, {})
        prop = _row_get(row, "property")
        if prop is not None and prop not in props:
            props[prop] = _row_get(row, "property_value")

    def of_kind(kind: str):
        return [(k, p) for k, p in objects.items() if k[0] == kind]

    meta = ViewMeta(describe=True)
    view_props = objects.get((None, None, None), {})
    meta.comment = view_props.get("COMMENT")
    meta.execute_as = view_props.get("EXECUTE_AS")
    meta.max_staleness = view_props.get("MAX_STALENESS")

    import_names: dict[str, str] = {}
    for (_, name, _), p in of_kind("IMPORT"):
        qualified = ".".join(x for x in (
            p.get("IMPORTED_SEMANTIC_VIEW_DATABASE_NAME"),
            p.get("IMPORTED_SEMANTIC_VIEW_SCHEMA_NAME"),
            p.get("IMPORTED_SEMANTIC_VIEW_NAME")) if x)
        import_names[name] = qualified
        meta.imports.append(qualified)

    def imported_from(p: dict) -> str | None:
        source = p.get("SOURCE_IMPORT")
        return None if source is None else import_names.get(source, source)

    for (_, name, _), p in of_kind("TABLE"):
        meta.tables.append(LogicalTable(
            name=name,
            base_table=".".join(x for x in (
                p.get("BASE_TABLE_DATABASE_NAME"), p.get("BASE_TABLE_SCHEMA_NAME"), p.get("BASE_TABLE_NAME")) if x),
            pk=parse_json_list(p.get("PRIMARY_KEY")),
            unique_keys=parse_json_list(p.get("UNIQUE_KEY")),
            synonyms=parse_json_list(p.get("SYNONYMS")),
            comment=p.get("COMMENT"),
            imported_from=imported_from(p),
        ))

    for (_, name, parent), p in of_kind("RELATIONSHIP"):
        ref_key = parse_json_list(p.get("REF_KEY"))
        is_range = any(isinstance(k, dict) and str(k.get("type", "")).upper() == "RANGE" for k in ref_key)
        meta.relationships.append(Relationship(
            name=name,
            table=p.get("TABLE") or parent,
            fk=parse_json_list(p.get("FOREIGN_KEY")),
            ref_table=p.get("REF_TABLE"),
            ref_key=ref_key,
            kind="RANGE" if is_range else "EQUI",
        ))

    for (kind, name, parent), p in objects.items():
        if kind not in MEMBER_KINDS:
            continue
        is_derived = kind == "DERIVED_METRIC"
        expression = p.get("EXPRESSION")
        labels = [str(x).lower() for x in parse_json_list(p.get("LABELS"))]
        member = Member(
            kind="METRIC" if is_derived else kind,
            table="" if is_derived else (p.get("TABLE") or parent or ""),
            name=name,
            is_derived=is_derived,
            data_type=p.get("DATA_TYPE"),
            expression=expression,
            comment=p.get("COMMENT"),
            synonyms=parse_json_list(p.get("SYNONYMS")),
            labels=labels,
            is_filter="filter" in labels,
            sample_values=parse_json_list(p.get("SAMPLE_VALUES")),
            is_enum=_parse_bool(p.get("IS_ENUM")),
            access=p.get("ACCESS_MODIFIER") or "PUBLIC",
            non_additive_by=parse_json_list(p.get("NON_ADDITIVE_DIMENSIONS")),
            using_relationships=parse_json_list(p.get("USING_RELATIONSHIPS")),
            is_lod=expression is not None and "FIXED DIMENSIONS" in expression.upper(),
            imported_from=imported_from(p),
        )
        meta.members[member_key(member.kind, member.table, member.name)] = member

    for (_, name, _), p in of_kind("VARIABLE"):
        meta.variables.append(Variable(
            name=name, data_type=p.get("DATA_TYPE"), default=p.get("DEFAULT_VALUE"), comment=p.get("COMMENT")))

    for (kind, name, parent), p in objects.items():
        if kind is None and name is None:
            continue
        if kind not in KNOWN_KINDS:
            meta.extras.append({"object_kind": kind, "object_name": name, "parent_entity": parent, "properties": p})

    return meta


def from_show_row(kind: str, table: str | None, name: str | None, comment: str | None,
                  synonyms: list, labels: list) -> Member:
    """A member built from a SHOW row, for when DESCRIBE didn't return it."""
    lowered = [str(x).lower() for x in labels]
    return Member(
        kind=kind,
        table=table or "",
        name=name or "",
        is_derived=kind == "METRIC" and not table,
        comment=comment,
        synonyms=list(synonyms),
        labels=lowered,
        is_filter="filter" in lowered,
    )


def _truncate(text: str, max_length: int = MAX_DESCRIPTION_LENGTH) -> str:
    return text if len(text) <= max_length else text[: max_length - 1] + "…"


def _kind_label(kind: str, is_filter: bool) -> str:
    if is_filter:
        return "Filter"
    return {"DIMENSION": "Dimension", "METRIC": "Metric", "FACT": "Fact"}.get(kind, kind)


def _text(value: Any) -> str:
    """Text.From equivalent for JSON scalars (M renders logicals as TRUE/FALSE)."""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def format_member_description(kind: str, table: str | None, comment: str | None,
                              synonyms: list | None = None, member: Member | None = None) -> str:
    """'[Metric · ORDERS] Total order value · Synonyms: sales, revenue · Values: F, O, P'."""
    is_filter = member is not None and member.is_filter
    table_label = "derived" if member is not None and member.is_derived else (table or None)
    header = "[" + SEPARATOR.join(x for x in (_kind_label(kind, is_filter), table_label) if x) + "]"
    comment_text = member.comment if member is not None and member.comment is not None else comment

    all_synonyms: list[str] = []
    for s in list(synonyms or []) + (member.synonyms if member else []):
        if str(s) not in all_synonyms:
            all_synonyms.append(str(s))

    sample_values = member.sample_values if member else []
    shown = [_text(v) for v in sample_values[:MAX_SAMPLE_VALUES]]
    values_text = None
    if shown:
        values_text = ("Values (complete): " if member.is_enum else "Values: ") + ", ".join(shown)
        if len(sample_values) > MAX_SAMPLE_VALUES:
            values_text += ", …"

    filter_text = f"Condition: {member.expression}" if is_filter and member.expression is not None else None
    non_additive = [str(x.get("dimension", "")) if isinstance(x, dict) else str(x)
                    for x in (member.non_additive_by if member else [])]
    parts = [
        header + ("" if not comment_text else " " + comment_text),
        filter_text,
        "Synonyms: " + ", ".join(all_synonyms) if all_synonyms else None,
        values_text,
        "Not additive over: " + ", ".join(non_additive) if non_additive else None,
        ("Uses relationship: " + ", ".join(str(x) for x in member.using_relationships)
         if member and member.using_relationships else None),
        f"Imported from {member.imported_from}" if member and member.imported_from else None,
    ]
    return _truncate(SEPARATOR.join(p for p in parts if p is not None))


def format_view_summary(meta: ViewMeta) -> str | None:
    """One-paragraph summary of the view: tables, relationships, filters, variables, imports."""
    if not meta.describe:
        return None

    def table_text(t: LogicalTable) -> str:
        return t.name + (f" (PK {', '.join(str(k) for k in t.pk)})" if t.pk else "")

    def rel_text(r: Relationship) -> str:
        return f"{r.table} → {r.ref_table}" + (" (range)" if r.kind == "RANGE" else "")

    def var_text(v: Variable) -> str:
        return v.name + (" (required)" if v.required else f" = {v.default}")

    filters = meta.filters  # DESCRIBE order, like the M parser
    parts = [
        meta.comment,
        "Tables: " + ", ".join(table_text(t) for t in meta.tables) if meta.tables else None,
        "Relationships: " + ", ".join(rel_text(r) for r in meta.relationships) if meta.relationships else None,
        "Filters: " + ", ".join(f"{m.table}.{m.name}" for m in filters) if filters else None,
        "Variables: " + ", ".join(var_text(v) for v in meta.variables) if meta.variables else None,
        "Imports: " + ", ".join(meta.imports) if meta.imports else None,
    ]
    return _truncate(". ".join(p for p in parts if p))


# ---------------------------------------------------------------------------
# Power BI model helpers (shared by pbit_generator and tmdl_generator)
# ---------------------------------------------------------------------------

DERIVED_METRICS_FOLDER = "Derived metrics"


def display_folder(col: Any) -> str | None:
    """Display folder for a semantic view column: its logical table, or 'Derived metrics'."""
    logical_table = getattr(col, "logical_table", None)
    if logical_table is None:
        return None  # not a semantic view column
    if logical_table == "":
        return DERIVED_METRICS_FOLDER if getattr(col, "kind", None) == "METRIC" else None
    return logical_table


def _term(name: str) -> str:
    return name.replace("_", " ").strip().lower()


def linguistic_metadata(tables: list[tuple[str, list[Any]]], culture: str = "en-US") -> dict | None:
    """
    Q&A / Copilot linguistic schema with the semantic view synonyms as authored terms.

    tables: (Power BI table name, columns) pairs; columns need .name and .synonyms.
    Returns None when no column has synonyms, so models without them are unchanged.
    """
    entities: dict[str, dict] = {}
    for table_name, columns in tables:
        for col in columns:
            synonyms = [s for s in getattr(col, "synonyms", None) or [] if str(s).strip()]
            if not synonyms:
                continue
            terms = [{_term(col.name): {"State": "Generated"}}]
            seen = {_term(col.name)}
            for synonym in synonyms:
                term = str(synonym).strip().lower()
                if term not in seen:
                    seen.add(term)
                    terms.append({term: {"Type": "Noun", "State": "Authored"}})
            entities[f"{_term(table_name).replace(' ', '_')}.{_term(col.name).replace(' ', '_')}"] = {
                "Definition": {"Binding": {"ConceptualEntity": table_name, "ConceptualProperty": col.name}},
                "State": "Generated",
                "Terms": terms,
            }
    if not entities:
        return None
    return {"Version": "1.0.0", "Language": culture, "Entities": entities}
