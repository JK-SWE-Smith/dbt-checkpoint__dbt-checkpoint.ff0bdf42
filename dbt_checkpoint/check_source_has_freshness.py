import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Set

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_source_schemas,
    red,
    yellow,
)


def has_freshness(
    paths: Sequence[str], required_freshness: Set[str], include_disabled: bool = False
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        source = schema.source_schema
        table = schema.table_schema
        merged = {**(source.get("freshness") or {}), **(table.get("freshness") or {})}
        # if filter is present, remove it because it's not a dictionary like
        # warn_after or error_after
        if "filter" in merged.keys():
            merged.pop("filter")
        freshness = {
            key
            for key, value in merged.items()
            if set(value.keys()) == {"count", "period"}
        }
        loaded = table.get("loaded_at_field") or source.get("loaded_at_field")
        if not loaded:
            status_code = 1
            print(
                f"{red(f'{schema.source_name}.{schema.table_name}')}: "
                f"is missing `loaded_at_field` which is required for freshness."
            )
        if not (freshness == required_freshness):
            status_code = 1
            missing_params = required_freshness.difference(freshness)
            result = "\n- ".join(list(missing_params))  # pragma: no mutate
            print(
                f"{red(f'{schema.source_name}.{schema.table_name}')}: "
                f"miss some required freshness parameters:"
                f"\n- {yellow(result)} "
            )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    parser.add_argument(
        "--required-freshness",
        nargs="+",
        required=True,
        help="Required freshness parameters (e.g., warn_after error_after)",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled sources",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    tracking = dbtCheckpointTracking()
    tracking.track()

    paths = args.paths if args.paths else manifest.get("nodes", {}).keys()

    status_code = has_freshness(
        paths=paths,
        required_freshness=set(args.required_freshness),
        include_disabled=args.include_disabled,
    ).get("status_code")

    return status_code


if __name__ == "__main__":
    exit(main())
