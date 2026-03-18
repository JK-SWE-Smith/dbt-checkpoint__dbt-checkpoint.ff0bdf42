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
    
    return missing_columns, wrong_type_columns
    missing_columns = []
    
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
    
    catalog_cols_lower = {col.lower(): col_info for col, col_info in catalog_columns.items()}
    wrong_type_columns = []


def check_model_columns_with_types(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    catalog: Dict[str, Any],
    required_columns: List[Dict[str, str]],
    exclude_pattern: str,
    include_disabled: bool = False,
) -> int:
    paths = get_missing_file_paths(
        paths, manifest, extensions=[".sql"], exclude_pattern=exclude_pattern
    )

    status_code = 0
    sqls = get_model_sqls(paths, manifest, include_disabled)
    filenames = set(sqls.keys())

    models = get_models(manifest, filenames, include_disabled=include_disabled)

    catalog_nodes = catalog.get("nodes", {})

    for model in models:
        catalog_node = catalog_nodes.get(model.model_id, {})
        if catalog_node:
            missing_columns, wrong_type_columns = check_required_columns(
                catalog_columns=catalog_node.get("columns", {}),
                required_columns=required_columns,
            )
            
            if missing_columns or wrong_type_columns:
                status_code = 1
                model_file = red(sqls.get(model.filename))
                print(f"Model {model_file} has column issues:")
                
                if missing_columns:
                    print(f"  Missing required columns:")
                    for col in missing_columns:
                        print(f"    - {yellow(col)}")
                
                if wrong_type_columns:
                    print(f"  Columns with incorrect types:")
                    for col in wrong_type_columns:
                        print(f"    - {red(col)}")
                print()
        else:
            status_code = 1
            print(
                f"Unable to find model `{red(model.model_id)}` in catalog file. "
                f"Make sure you run `dbt docs generate` before executing this hook."
            )
    return status_code


def main(argv: Optional[Sequence[str]]=None) -> int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_catalog_args(parser)

    parser.add_argument(
        "--required-columns",
        dest="required_columns",
        type=str,
        required=True,
        help="JSON string of required columns, e.g., '[{\"name\": \"id\", \"type\": \"INT\"}, {\"name\": \"created_at\", \"type\": \"TIMESTAMP\"}]'",
    )
    parser.add_argument(
        "--exclude",
        dest="exclude",
        type=str,
        default="",
        help="Exclude patterns for model files",
    )
    parser.add_argument(
        "--include-disabled",
        dest="include_disabled",
        action="store_true",
        help="Include disabled models",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)
    catalog = get_dbt_catalog(args)

    required_columns = []
    try:
        import json
        required_columns = json.loads(args.required_columns)
    except json.JSONDecodeError as e:
        print(f"Error parsing required_columns: {e}")
        return 1

    status_code = check_model_columns_with_types(
        paths=args.paths,
        manifest=manifest,
        catalog=catalog,
        required_columns=required_columns,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )

    return status_code


if __name__ == "__main__":
    exit(main())