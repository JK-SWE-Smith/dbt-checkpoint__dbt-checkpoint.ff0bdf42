import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_filenames,
    get_macro_schemas,
    get_macro_sqls,
    get_macros,
    get_missing_file_paths,
    red,
)


def has_description(paths: Sequence[str], manifest: Dict[str, Any],
    exclude_pattern: str) -> Dict[str, Any]:
    """Check if macros have description."""
    # Get macros from the paths
    macros = get_macros(paths=paths, manifest=manifest, exclude_pattern=exclude_pattern)

    # Check each macro for a description
    status_code = 0
    for macro in macros:
        macro_name = macro.get("name")
        macro_unique_id = macro.get("unique_id")
        description = macro.get("description")

        if not description:
            print(f"Macro {macro_name} ({macro_unique_id}) does not have description.")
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
        paths=args.filenames, manifest=manifest, exclude_pattern=args.exclude
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the macro has description.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
