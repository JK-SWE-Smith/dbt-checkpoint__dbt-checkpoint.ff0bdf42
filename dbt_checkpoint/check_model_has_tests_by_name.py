import argparse
import os
import time
from itertools import groupby
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    ParseDict,
    Test,
    add_default_args,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
    get_parent_childs,
)


def check_test_cnt(paths: Sequence[str], manifest: Dict[str, Any],
    required_tests: Dict[str, int], exclude_pattern: str, include_disabled:
    bool=False) -> int:
    """Check if models have the required number of tests."""
    # Get model SQL files from paths
    model_sqls = get_model_sqls(paths, exclude_pattern)

    # Get models from manifest
    models = get_models(manifest, model_sqls)

    # If there are no models, return 0 (nothing to check)
    if not models:
        return 0

    # Get parent-child relationships from manifest
    parent_childs = get_parent_childs(manifest, models, include_disabled)

    # Check tests for each model
    for model in models:
        # Get tests for this model
        children = parent_childs.get(model, {})
        tests = children.get("test", [])

        # Count tests by name
        test_counts: Dict[str, int] = {}
        for test in tests:
            test_name = test.get("name", "")
            if test_name:
                test_counts[test_name] = test_counts.get(test_name, 0) + 1

        # Check if required tests meet the minimum count
        for test_name, required_cnt in required_tests.items():
            actual_cnt = test_counts.get(test_name, 0)
            if actual_cnt < required_cnt:
                return 1

    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--tests",
        metavar="KEY=VALUE",
        nargs="+",
        required=True,
        help="Set a number of key-value pairs."
        " Key is name of test and value is required "
        "minimal number of tests eg. --test unique=1 not_null=2"
        "(do not put spaces before or after the = sign)."
        "",
        action=ParseDict,
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    required_tests = {}
    for test_type, cnt in args.tests.items():
        try:
            test_cnt = int(cnt)
        except ValueError:
            parser.error(f"Unable to cast {cnt} to int.")
        required_tests[test_type] = test_cnt

    end_time = time.time()

    status_code = check_test_cnt(
        paths=args.filenames,
        manifest=manifest,
        required_tests=required_tests,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check model has tests by name",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
