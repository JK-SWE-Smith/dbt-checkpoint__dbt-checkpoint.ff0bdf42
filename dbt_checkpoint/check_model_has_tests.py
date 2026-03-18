import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    Test,
    add_default_args,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
    get_parent_childs,
)


def check_test_cnt(paths: Sequence[str], manifest: Dict[str, Any], test_cnt: int, exclude_pattern: str, include_disabled: bool=False) -> int:
    """Check that models have at least the minimum number of tests."""
    # Get models from the manifest based on paths
    models = get_models(
        paths=paths,
        manifest=manifest,
        exclude_pattern=exclude_pattern,
        include_disabled=include_disabled,
    )

    # If no models found, return success (nothing to check)
    if not models:
        return 0

    # Check each model for test count
    for model in models:
        # Get tests associated with this model
        tests = get_parent_childs(
            manifest=manifest,
            obj=model,
            parent_node=None,
            child_node="test",
            exclude_pattern=exclude_pattern,
        )

        # Check if the number of tests meets the minimum requirement
        if len(tests) < test_cnt:
            return 1

    return 0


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
    status_code = check_test_cnt(
        paths=args.filenames,
        manifest=manifest,
        test_cnt=args.test_cnt,
        exclude_pattern=args.exclude,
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
            "description": "Check model has tests",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
