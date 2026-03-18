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


def has_freshness(paths: Sequence[str], required_freshness: Set[str],
    include_disabled: bool=False) -> Dict[str, Any]:
    manifest = get_dbt_manifest()
    source_schemas = get_source_schemas(manifest, include_disabled)

    status_code = 0
    for source in source_schemas:
        source_name = source.get("name")
        source_package = source.get("package_name")
        schema_name = source.get("schema_name")
        # build source identifier: could be just schema.name or package.schema.name
        if source_package:
            source_path = f"{source_package}.{schema_name}.{source_name}"
        else:
            source_path = f"{schema_name}.{source_name}"

        # if paths are provided, check if source path is in the paths
        if paths and source_path not in paths:
            continue

        # check for required freshness
        for freshness in required_freshness:
            if freshness not in source:
                print(f"Source {source_path} is missing required freshness: {freshness}")
                status_code = 1

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--freshness",
        nargs="+",
        required=True,
        choices=["warn_after", "error_after"],
        help="List of required freshness options.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = has_freshness(
        paths=args.filenames,
        required_freshness=set(args.freshness),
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
            "description": "Check the source has the freshness.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
