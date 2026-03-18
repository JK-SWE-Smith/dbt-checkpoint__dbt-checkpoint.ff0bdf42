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


def has_meta_key(paths: Sequence[str], meta_keys: Sequence[str],
    allow_extra_keys: bool, include_disabled: bool=False) -> Dict[str, Any]:
    """Check if sources have required meta keys."""
    # Get source schemas
    source_schemas = get_source_schemas(paths, include_disabled)

    # If no sources found, return success
    if not source_schemas:
        return {"status_code": 0}

    status_code = 0

    # Check each source for required meta keys
    for schema in source_schemas:
        source_name = schema.get("name", "unknown")
        meta = schema.get("meta", {})

        # Check if all required meta keys are present
        missing_keys = set(meta_keys) - set(meta.keys())
        if missing_keys:
            print(f"Source '{source_name}' is missing meta keys: {', '.join(sorted(missing_keys))}")
            status_code = 1

        # If extra keys not allowed, check for extra keys
        if not allow_extra_keys:
            extra_keys = set(meta.keys()) - set(meta_keys)
            if extra_keys:
                print(f"Source '{source_name}' has extra meta keys: {', '.join(sorted(extra_keys))}")
                status_code = 1

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_meta_keys_args(parser)
    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = has_meta_key(
        paths=args.filenames,
        meta_keys=args.meta_keys,
        allow_extra_keys=args.allow_extra_keys,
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
            "description": "Check the source has keys in the meta part.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return not hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
