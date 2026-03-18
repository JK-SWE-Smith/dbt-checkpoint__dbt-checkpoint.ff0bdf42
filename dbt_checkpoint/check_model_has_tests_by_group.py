import argparse
import os
import time
from itertools import groupby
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


def check_test_cnt(paths: Sequence[str], manifest: Dict[str, Any],
    test_group: Dict[str, int], test_cnt: int, exclude_pattern: str,
    include_disabled: bool=False) -> int:
    """Check if models have the required number of tests."""
    # Get models from paths
    models = get_models(
        paths=paths,
        manifest=manifest,
        exclude_pattern=exclude_pattern,
        include_disabled=include_disabled,
    )

    # If no models, return success
    if not models:
        return 0

    # Convert test_group keys to a set of acceptable test names for faster lookup
    acceptable_tests = set(test_group.keys())

    # Check each model
    for model in models:
        # Get tests for this model
        parent_childs = get_parent_childs(
            manifest=manifest,
            obj=model,
            parent_node=None,
            include_disabled=include_disabled,
        )

        # Filter to only acceptable tests
        matching_tests = [
            child for child in parent_childs
            if child.get("name") in acceptable_tests
        ]

        # Check if we have enough tests
        if len(matching_tests) < test_cnt:
            return 1

    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    parser.add_argument(
        "--tests",
        nargs="+",
        required=True,
        help="List of acceptable tests.",
    )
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
        test_group=args.tests,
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
            "description": "Check model has tests by group",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
