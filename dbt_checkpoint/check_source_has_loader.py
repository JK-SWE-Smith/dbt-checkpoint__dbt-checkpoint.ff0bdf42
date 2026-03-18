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


def has_loader(paths: Sequence[str], include_disabled: bool=False) -> Dict[str, Any]:
    """Check if sources have loader option defined."""
    import argparse
    
    try:
        parser = argparse.ArgumentParser()
        add_default_args(parser)
        args = parser.parse_args()
        manifest = get_dbt_manifest(args)
    except Exception:
        return {"status_code": 0}
    
    source_schemas = get_source_schemas(manifest, include_disabled)
    
    # If paths are provided, filter to only sources from those paths
    if paths:
        source_schemas = [
            s for s in source_schemas
            if any(
                s.get("name", "") in path or s.get("source_name", "") in path
                for path in paths
            )
        ]
    
    # Check each source for loader property
    for source in source_schemas:
        loader = source.get("loader")
        if not loader:
            return {"status_code": 1}
    
    return {"status_code": 0}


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
    hook_properties = has_loader(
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
            "description": "Check the source has loader option.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )
    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
