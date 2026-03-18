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
)


def validate_tags(paths: Sequence[str], tags: Sequence[str],
    include_disabled: bool=False) -> Dict[str, Any]:
    """Check that sources have valid tags."""
    status_code = 0
    manifest = get_dbt_manifest()
    
    # Get source schemas
    source_schemas = get_source_schemas(manifest, include_disabled)
    
    # If no sources, return success
    if not source_schemas:
        return {"status_code": status_code}
    
    # Check each source for required tags
    for source in source_schemas:
        source_tags = source.get("tags", [])
        # Check if source has at least one of the required tags
        if not any(tag in tags for tag in source_tags):
            status_code = 1
            break
    
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--tags",
        nargs="+",
        required=True,
        help="A list of tags that source can have.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = validate_tags(
        paths=args.filenames, tags=args.tags, include_disabled=args.include_disabled
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the source has valid tags.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
