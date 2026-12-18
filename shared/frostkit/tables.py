"""The eight tables of BUILD_PLAN 3.4: logical name -> physical name, keys and indexes.

`template.yaml` declares the same tables for AWS (a test keeps the two in step); `create_all` makes them
under moto for tests and local runs. Every key attribute is a string.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Index:
    name: str
    hash_key: str
    range_key: str | None = None


@dataclass(frozen=True)
class Table:
    logical: str
    hash_key: str
    range_key: str | None = None
    indexes: tuple[Index, ...] = ()

    @property
    def env_var(self) -> str:
        return "TABLE_" + self.logical.upper()

    @property
    def default_name(self) -> str:
        return "frost-" + self.logical.replace("_", "-")

    @property
    def name(self) -> str:
        """Physical name: `TABLE_<LOGICAL>` if set (the template sets it), else `frost-<logical>`."""
        return os.environ.get(self.env_var) or self.default_name


TABLES: dict[str, Table] = {
    t.logical: t
    for t in (
        Table(
            "farmers", "farmerId", indexes=(Index("byCell", "cellId", "farmerId"), Index("byKind", "kind", "farmerId"))
        ),
        Table("risk", "cellId", "date", indexes=(Index("byDate", "date", "cellId"),)),
        Table(
            "reports",
            "cellDate",
            "farmerId",
            indexes=(Index("byDate", "date", "cellFarmer"), Index("byRecent", "kind", "reportedAt")),
        ),
        Table("alerts", "farmerId", "date"),
        Table("runs", "date", "runId"),
        Table("areas", "cellId"),
        Table("messages", "messageKey"),
        Table("push_subs", "farmerId"),
    )
}


def spec(logical: str) -> Table:
    try:
        return TABLES[logical]
    except KeyError:
        raise KeyError(f"unknown table {logical!r}; known: {', '.join(TABLES)}") from None


def _key_schema(hash_key: str, range_key: str | None) -> list[dict]:
    schema = [{"AttributeName": hash_key, "KeyType": "HASH"}]
    if range_key:
        schema.append({"AttributeName": range_key, "KeyType": "RANGE"})
    return schema


def create_table_args(table: Table) -> dict:
    """Arguments for `CreateTable`, on-demand, indexes projecting all attributes."""
    attrs = {table.hash_key, table.range_key} | {k for i in table.indexes for k in (i.hash_key, i.range_key)}
    args: dict = {
        "TableName": table.name,
        "BillingMode": "PAY_PER_REQUEST",
        "KeySchema": _key_schema(table.hash_key, table.range_key),
        "AttributeDefinitions": [{"AttributeName": a, "AttributeType": "S"} for a in sorted(attrs - {None})],
    }
    if table.indexes:
        args["GlobalSecondaryIndexes"] = [
            {
                "IndexName": i.name,
                "KeySchema": _key_schema(i.hash_key, i.range_key),
                "Projection": {"ProjectionType": "ALL"},
            }
            for i in table.indexes
        ]
    return args


def create_all(dynamodb_client) -> None:
    """Create every table that does not exist yet (used under moto)."""
    existing = set(dynamodb_client.list_tables()["TableNames"])
    for table in TABLES.values():
        if table.name not in existing:
            dynamodb_client.create_table(**create_table_args(table))
