import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, FrozenSet, Optional, Sequence, Set, Tuple

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_catalog_args,
    add_default_args,
    get_dbt_catalog,
    get_dbt_manifest,
    get_json,
    get_source_schemas,
)


def compare_source_columns(
    catalog_columns: Dict[str, Any], schema_columns: Sequence[Dict[str, Any]]
) -> Tuple[Set[str], Set[str]]:
    catalog_cols = {col.lower() for col in catalog_columns.keys()}
    schema_cols = {str(col.get("name")).lower() for col in schema_columns if col.get("name")}
    schema_only = schema_cols.difference(catalog_cols)
    catalog_only = catalog_cols.difference(schema_cols)
    return schema_only, catalog_only


def get_catalog_nodes(catalog: Dict[str, Any]) -> Dict[FrozenSet[str], Any]:
    catalog_nodes = {}
    for node_id, node in catalog.get("sources", {}).items():
        key_split = node_id.split(".")
        source_name = key_split[-2]
        table_name = key_split[-1]
        catalog_nodes[frozenset([source_name, table_name])] = node
    return catalog_nodes


def check_source_columns(paths: Sequence[str], catalog: Dict[str, Any],
    include_disabled: bool=False) -> Dict[str, Any]:
    # Get source schemas from the paths
    source_schemas = get_source_schemas(paths, include_disabled)

    # Get catalog nodes from the catalog
    catalog_nodes = get_catalog_nodes(catalog)

    # Compare columns for each source
    status_code = 0
    for schema in source_schemas:
        source_name = schema.get("name")
        tables = schema.get("tables", [])

        for table in tables:
            table_name = table.get("name")
            schema_columns = table.get("columns", [])

            # Get the corresponding catalog node
            key = frozenset([source_name, table_name])
            catalog_node = catalog_nodes.get(key)

            if catalog_node:
                catalog_columns = catalog_node.get("columns", {})

                # Compare columns using the existing function
                schema_only, catalog_only = compare_source_columns(
                    catalog_columns, schema_columns
                )

                # If there are mismatches, set status_code to 1 (error)
                if schema_only or catalog_only:
                    status_code = 1

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_catalog_args(parser)

    args = parser.parse_args(argv)

    try:
        catalog = get_dbt_catalog(args)
    except JsonOpenError as e:
        print(f"Unable to load catalog file ({e})")
        return 1

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = check_source_columns(
        paths=args.filenames, catalog=catalog, include_disabled=args.include_disabled
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the source has all columns in the properties file.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
