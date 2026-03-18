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
    get_macros,
    validate_meta_keys,
)


def has_meta_key(paths: Sequence[str], manifest: Dict[str, Any], meta_keys: Sequence[str], allow_extra_keys: bool) -> Dict[str, Any]:
    """TODO: Implement this function"""
    # Get filenames from paths
    filenames = get_filenames(paths)

    # Get macros from manifest
    macros = get_macros(manifest, filenames)

    # Check each macro for required meta keys
    status_code = 0
    for macro in macros:
        macro_name = macro.get("name")
        macro_meta = macro.get("meta", {})

        # Validate meta keys for this macro
        is_valid, error_msg = validate_meta_keys(
            macro_meta,
            meta_keys,
            allow_extra_keys,
        )

        if not is_valid:
            print(f"Macro '{macro_name}' {error_msg}")
            status_code = 1
            break

    return {"status_code": status_code}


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
            "description": "Check the macro has meta keys.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
