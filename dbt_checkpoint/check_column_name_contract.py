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


def check_column_name_contract(
    paths: Sequence[str],
    pattern: str,
    dtypes: Sequence[str],
    catalog: Dict[str, Any],
    manifest: Dict[str, Any],
    exclude_pattern: str,
    include_disabled: bool,
) -> Dict[str, Any]:
    paths = get_missing_file_paths(
        paths, manifest, extensions=[".sql"], exclude_pattern=exclude_pattern
    )

    status_code = 0
    sqls = get_filenames(paths, [".sql"])
    filenames = set(sqls.keys())
    models = get_models(manifest, filenames, include_disabled=include_disabled)
    
    catalog_nodes = catalog.get("nodes", {})

    for model in models:
        catalog_node = catalog_nodes.get(model.model_id, {})
        if catalog_node:
            for col in catalog_node.get('columns', {}).values():
                col_name = col.get("name")
                col_type = col.get("type")
            
                # Check all files on dtypes follow naming pattern
                if any(col_type.lower() == dtype.lower() for dtype in dtypes):
                    if re.match(pattern, col_name, re.IGNORECASE) is None:
                        status_code = 1
                        print(
                            f"model {red(model.model_id)}, in file {yellow(model.filename + '.sql')} \n"
                            f"{yellow(col_name)}: column is of type {yellow(col_type)} and "
                            f"does not match regex pattern {yellow(pattern)}."
                        )

                # Check all files with naming pattern are one of dtypes
                elif re.match(pattern, col_name, re.IGNORECASE):
                    status_code = 1
                    print(
                        f"model {red(model.model_id)}, in file {yellow(model.filename + '.sql')} \n"
                        f"{yellow(col_name)}: name matches regex pattern {yellow(pattern)} "
                        f"and is of type {yellow(col_type)} instead of {yellow(', '.join(dtypes))}."
                    )

        else:
            status_code = 1
            print(
                f"Unable to find model `{red(model.model_id)}` in catalog file. "
                f"Make sure you run `dbt docs generate` before executing this hook."
            )

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_catalog_args(parser)

    parser.add_argument(
        "--pattern",
        type=str,
        required=True,
        help="Regex pattern to match column names",
    )
    parser.add_argument(
        "--dtypes",
        nargs="+",
        required=True,
        help="Data types that should follow the naming pattern",
    )
    parser.add_argument(
        "--exclude-pattern",
        type=str,
        default=None,
        help="Regex pattern to exclude files",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled models",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)
    catalog = get_dbt_catalog(args)

    results = check_column_name_contract(
        paths=args.paths,
        pattern=args.pattern,
        dtypes=args.dtypes,
        catalog=catalog,
        manifest=manifest,
        exclude_pattern=args.exclude_pattern,
        include_disabled=args.include_disabled,
    )

    with dbtCheckpointTracking() as tracking:
        tracking.track(
            event_name="check_column_name_contract",
            manifest=args.manifest,
            properties={
                "status_code": results.get("status_code"),
                "pattern": args.pattern,
                "dtypes": args.dtypes,
            },
        )

    return results.get("status_code")


if __name__ == "__main__":
    exit(main())
