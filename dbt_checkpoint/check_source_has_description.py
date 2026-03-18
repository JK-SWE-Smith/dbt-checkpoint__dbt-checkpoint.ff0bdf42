import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_source_schemas,
    red,
)


def has_description(paths: Sequence[str], include_disabled: bool=False) -> Dict[
    str, Any]:
    """Check if sources have description."""
    # Create a namespace to pass to get_dbt_manifest
    class Args:
        pass
    
    args = Args()
    args.manifest = None
    args.filenames = paths
    args.include_disabled = include_disabled
    
    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return {"status_code": 1}
    
    source_schemas = get_source_schemas(manifest, paths, include_disabled)
    
    # Check if all sources have descriptions
    status_code = 0
    for schema in source_schemas:
        source_name = schema.get("name", "unknown")
        description = schema.get("description", "")
        if not description:
            print(red(f"Source '{source_name}' does not have a description."))
            status_code = 1
    
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = has_description(
        paths=args.filenames, include_disabled=args.include_disabled
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the source has description.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )
    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main()) 