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
    get_filenames,
    get_seeds,
    validate_meta_keys,
)


def has_meta_key(paths: Sequence[str], manifest: Dict[str, Any], meta_keys:
    Sequence[str], allow_extra_keys: bool) ->Dict[str, Any]:
    """Check if seed files have required meta keys."""
    status_code = 0
    errors = []

    # Get all seed nodes from the manifest
    seeds = get_seeds(manifest)

    # Get filenames from paths
    filenames = get_filenames(paths)

    # Filter seeds to only include those in the given paths
    filtered_seeds = [
        seed for seed in seeds
        if seed.get("filename") in filenames
    ]

    # Check each seed for required meta keys
    for seed in filtered_seeds:
        seed_name = seed.get("name", "unknown")
        meta = seed.get("meta", {})

        # Validate meta keys
        is_valid, error_msg = validate_meta_keys(
            meta_keys=meta_keys,
            allow_extra_keys=allow_extra_keys,
            meta=meta,
        )

        if not is_valid:
            status_code = 1
            errors.append(f"{seed_name}: {error_msg}")

    return {
        "status_code": status_code,
        "errors": errors,
    }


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
        manifest=manifest,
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
            "description": "Check seed has meta keys.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
