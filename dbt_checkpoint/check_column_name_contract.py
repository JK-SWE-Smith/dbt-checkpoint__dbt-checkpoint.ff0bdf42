import argparse
import os
import re
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_catalog_args,
    add_default_args,
    get_dbt_catalog,
    get_dbt_manifest,
    get_filenames,
    get_missing_file_paths,
    get_models,
    red,
    yellow,
)


def check_column_name_contract(paths: Sequence[str], pattern: str, dtypes:
    Sequence[str], catalog: Dict[str, Any], manifest: Dict[str, Any],
    exclude_pattern: str, include_disabled: bool) -> Dict[str, Any]:
    """Check that column names match the pattern and have expected data types."""
    # Initialize return values
    status_code = 0
    errors = []

    # Compile the regex pattern
    regex = re.compile(pattern)
    exclude_regex = re.compile(exclude_pattern) if exclude_pattern else None

    # Get models from manifest
    models = get_models(
        manifest=manifest,
        paths=paths,
        include_disabled=include_disabled,
    )

    # Convert dtypes to uppercase for case-insensitive comparison
    dtypes_upper = [dt.upper() for dt in dtypes]

    # Check each model
    for model in models:
        model_name = model.get("name")
        schema = model.get("schema")
        database = model.get("database")

        # Find columns for this model in the catalog
        # The catalog nodes are keyed by unique_id (e.g., 'model.my_project.model_name')
        columns = {}
        if "nodes" in catalog:
            for node_unique_id, node_data in catalog.get("nodes", {}).items():
                # Check if this is a model node and matches our model
                if node_unique_id.startswith("model."):
                    node_name = node_data.get("name")
                    node_schema = node_data.get("schema")
                    if node_name == model_name and node_schema == schema:
                        columns = node_data.get("columns", {})
                        break

        # Check each column
        for col_name, col_info in columns.items():
            # Skip if column matches exclude pattern
            if exclude_regex and exclude_regex.search(col_name):
                continue

            # Check if column matches the required pattern
            if regex.search(col_name):
                col_dtype = col_info.get("type", "").upper()
                # Verify the data type is in the expected list
                if col_dtype not in dtypes_upper:
                    errors.append(
                        f"{red(model_name)}.{col_name}: "
                        f"expected {', '.join(dtypes)}, "
                        f"found {col_dtype}"
                    )
                    status_code = 1

    return {"status_code": status_code, "errors": errors}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_catalog_args(parser)

    parser.add_argument(
        "--pattern",
        type=str,
        required=True,
        help="Regex pattern to match column names.",
    )
    parser.add_argument(
        "--dtypes",
        nargs="+",
        required=True,
        help="Expected data types for the matching columns.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    try:
        catalog = get_dbt_catalog(args)
    except JsonOpenError as e:
        print(f"Unable to load catalog file ({e})")
        return 1

    start_time = time.time()
    hook_properties = check_column_name_contract(
        paths=args.filenames,
        pattern=args.pattern,
        dtypes=args.dtypes,
        catalog=catalog,
        manifest=manifest,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )

    end_time = time.time()

    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check column name abides to contract.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
