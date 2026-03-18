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
    get_exposures,
    validate_meta_keys,
)


def has_meta_key(paths: Sequence[str], meta_keys: Sequence[str],
    allow_extra_keys: bool) -> Dict[str, Any]:
    """TODO: Implement this function"""
    try:
        manifest = get_dbt_manifest()
    except JsonOpenError:
        return {"status_code": 1}

    exposures = get_exposures(manifest)

    # If paths are provided, filter exposures to only include those in paths
    if paths:
        exposures = [
            e for e in exposures
            if e.get("name") in paths or e.get("resource_id") in paths
        ]

    for exposure in exposures:
        meta = exposure.get("meta", {})
        if not validate_meta_keys(meta, meta_keys, allow_extra_keys):
            return {"status_code": 1}

    return {"status_code": 0}


def main(argv: Optional[Sequence[str]] = None) -> int:  # pragma: no cover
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
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the exposure has keys in the meta part.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
