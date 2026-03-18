import argparse
import os
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_catalog_args,
    add_default_args,
    get_dbt_catalog,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
    red,
    yellow,
)


def check_required_columns(
    catalog_columns: Dict[str, Any], required_columns: List[Dict[str, str]]
) -> Tuple[List[str], List[str]]:
    missing_columns = []
    wrong_type_columns = []
    
    catalog_cols_lower = {col.lower(): col_info for col, col_info in catalog_columns.items()}
    
    for req_col in required_columns:
        col_name = req_col["name"].lower()
        col_type = req_col["type"].upper()
        
        if col_name not in catalog_cols_lower:
            missing_columns.append(f"{req_col['name']} ({req_col['type']})")
        else:
            actual_type = catalog_cols_lower[col_name].get("type", "").upper()
            if actual_type != col_type:
                wrong_type_columns.append(
                    f"{req_col['name']} (expected: {req_col['type']}, actual: {actual_type})"
                )
    
    return missing_columns, wrong_type_columns


def check_model_columns_with_types(paths: Sequence[str], manifest: Dict[str,
    Any], catalog: Dict[str, Any], required_columns: List[Dict[str, str]],
    exclude_pattern: str, include_disabled: bool=False) ->int:
    """Check that models have required columns with specified types."""
    # Get models from manifest based on paths
    models = get_models(paths, manifest, exclude_pattern, include_disabled)

    # If no models found, return success
    if not models:
        return 0

    # Track all issues
    all_missing_columns = []
    all_wrong_type_columns = []

    # Check each model
    for model in models:
        model_name = model.get("name")
        model_unique_id = model.get("unique_id")

        # Find model in catalog - nodes are keyed by unique_id
        catalog_nodes = catalog.get("nodes", {})
        catalog_node = catalog_nodes.get(model_unique_id)

        if catalog_node is None:
            # Model not in catalog, skip
            continue

        # Get columns from catalog
        catalog_columns = catalog_node.get("columns", {})

        # Check required columns
        missing_columns, wrong_type_columns = check_required_columns(
            catalog_columns, required_columns
        )

        # Prepend model name to make issues identifiable
        if missing_columns:
            all_missing_columns.extend(
                [f"{model_name}.{col}" for col in missing_columns]
            )
        if wrong_type_columns:
            all_wrong_type_columns.extend(
                [f"{model_name}.{col}" for col in wrong_type_columns]
            )

    # Print results
    if all_missing_columns:
        print(red("Missing columns:"))
        for col in all_missing_columns:
            print(f"  - {col}")

    if all_wrong_type_columns:
        print(red("Wrong column types:"))
        for col in all_wrong_type_columns:
            print(f"  - {col}")

    # Return 0 if no issues, 1 otherwise
    if all_missing_columns or all_wrong_type_columns:
        return 1

    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_catalog_args(parser)
    parser.add_argument(
        "--columns",
        required=True,
        help='Required columns with types in JSON format. Example: [{"name": "_loaded_at", "type": "timestamp"}, {"name": "_updated_at", "type": "timestamp"}]',
        metavar='[{"name": "_loaded_at", "type": "timestamp"}]',
        dest="columns",
        type=str,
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

    try:
        import json
        required_columns = json.loads(args.columns)
    except json.JSONDecodeError as e:
        print(f"Invalid JSON in --columns argument: {e}")
        return 1

    if not isinstance(required_columns, list):
        print("--columns argument must be a JSON array")
        return 1

    for col in required_columns:
        if not isinstance(col, dict) or "name" not in col or "type" not in col:
            print("Each column in --columns must be an object with 'name' and 'type' keys")
            return 1

    start_time = time.time()
    status_code = check_model_columns_with_types(
        paths=args.filenames,
        manifest=manifest,
        catalog=catalog,
        required_columns=required_columns,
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
            "description": "Check model has columns with specified types",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())