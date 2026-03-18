import argparse
import os
import time
from itertools import groupby
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    Test,
    add_default_args,
    get_dbt_manifest,
    get_parent_childs,
    get_source_schemas,
)


def check_test_cnt(paths: Sequence[str], manifest: Dict[str, Any],
    test_group: Dict[str, int], test_cnt: int, include_disabled: bool=False
    ) -> Dict[str, Any]:
    """Check if sources have the required number of tests."""
    status_code = 0
    all_results = []

    # Get parent-child relationships from manifest
    parent_childs = get_parent_childs(
        manifest=manifest,
        paths=paths,
        include_disabled=include_disabled,
    )

    # Iterate over each parent (source) and its children (tests)
    for parent, children in parent_childs.items():
        # Count tests that match the test_group criteria
        test_counts = {}
        for test in children:
            test_name = test.name
            if test_name in test_group:
                test_counts[test_name] = test_counts.get(test_name, 0) + 1

        # Check if all required tests in test_group have sufficient counts
        has_enough_tests = True
        for test_name, required_cnt in test_group.items():
            actual_cnt = test_counts.get(test_name, 0)
            if actual_cnt < required_cnt:
                has_enough_tests = False
                break

        # Also check total test count
        total_matching_tests = sum(test_counts.values())
        if total_matching_tests < test_cnt:
            has_enough_tests = False

        if not has_enough_tests:
            status_code = 1
            all_results.append(
                {
                    "parent": parent,
                    "test_counts": test_counts,
                    "test_group": test_group,
                    "test_cnt": test_cnt,
                }
            )

    return {"status_code": status_code, "results": all_results}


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
    hook_properties = check_test_cnt(
        paths=args.filenames,
        manifest=manifest,
        test_group=args.tests,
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
            "description": "Check the source has a number of tests by group.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
