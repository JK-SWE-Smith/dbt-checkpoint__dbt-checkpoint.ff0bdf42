import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    add_meta_keys_args,
    get_dbt_manifest,
    get_source_schemas,
    red,
    yellow,
)


def has_meta_key(
    paths: Sequence[str],
    meta_keys: Sequence[str],
    allow_extra_keys: bool,
    include_disabled: bool = False,
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        schema_meta = set(schema.source_schema.get("meta", {}).keys())
        table_meta = set(schema.table_schema.get("meta", {}).keys())
        if allow_extra_keys:
            diff = not set(meta_keys).issubset(set(schema_meta | table_meta))
        else:
            diff = not (set(meta_keys) == schema_meta | table_meta)
        if diff:
            status_code = 1
            print(
                f"{schema.source_name}.{schema.table_name} meta keys don't match. \n"
                f"Provided: {yellow(', '.join(list(meta_keys)))}\n"
                f"Actual: {red(', '.join(list(schema_meta | table_meta)))}\n"
            )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) ->int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    parser = add_meta_keys_args(parser)
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled sources",
    )
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    if args.meta_keys is None:
        print("'meta-keys' are required")
        return 1

    status_code = has_meta_key(
        paths=args.paths,
        meta_keys=args.meta_keys,
        allow_extra_keys=args.allow_extra_keys,
        include_disabled=args.include_disabled,
    ).get("status_code", 1)

    return status_code


if __name__ == "__main__":
    exit(main())
