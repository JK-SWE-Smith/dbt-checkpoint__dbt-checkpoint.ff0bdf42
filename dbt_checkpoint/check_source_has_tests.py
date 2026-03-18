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
    get_parent_childs,
    get_source_schemas,
    red,
    yellow,
)


def check_test_cnt(paths: Sequence[str], manifest: Dict[str, Any], test_cnt: int, include_disabled: bool = False) -> Dict[str, Any]:
    """Check that sources have a minimum number of tests."""
    status_code = 0
    sources = get_source_schemas(manifest, include_disabled)

    for path in paths:
        # Get the path without extension to find the source
        path_obj = Path(path)
        source_name = path_obj.stem

        # Find the source in the sources dict
        source_found = False
        for source in sources:
            if source.get("name") == source_name:
                source_found = True
                # Get tests for this source
                tests = source.get("tests", [])
                if len(tests) < test_cnt:
                    status_code = 1
                    break

        if not source_found:
            status_code = 1

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--test-cnt",
        type=int,
        default=1,
        help="Minimum number of tests required.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = check_test_cnt(
        paths=args.filenames,
        manifest=manifest,
        test_cnt=args.test_cnt,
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
            "description": "Check the source has a number of tests.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
