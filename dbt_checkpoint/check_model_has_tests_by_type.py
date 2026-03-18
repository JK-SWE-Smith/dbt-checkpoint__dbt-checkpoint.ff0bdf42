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
    """Check if models have the required number of tests by type."""
    # Get paths that are missing from the manifest
    missing = get_missing_file_paths(paths, manifest)
    
    # Get all model SQL files
    model_sqls = get_model_sqls(paths, manifest, exclude_pattern)
    
    # Get the models from the paths
    models = get_models(manifest, model_sqls, include_disabled)
    
    # If there are no models to check, return success
    if not models:
        return 0
    
    # Get parent-child relationships to find tests for each model
    _, childs = get_parent_childs(manifest, children_names=model_sqls)
    
    # Check each model for required tests
    for model in models:
        model_name = model.name
        # Get tests for this model
        tests = childs.get(model_name, [])
        
        # Count tests by type (data or schema)
        test_counts = {"data": 0, "schema": 0}
        for test in tests:
            test_type = test.test_type if hasattr(test, 'test_type') else "schema"
            if test_type in test_counts:
                test_counts[test_type] += 1
        
        # Check if required tests are met
        for test_type, required_cnt in required_tests.items():
            if test_counts.get(test_type, 0) < required_cnt:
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
        " Key is type of test (data or schema) and value is required "
        "minimal number of tests eg. --test data=1 schema=2"
        "(do not put spaces before or after the = sign). "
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
        allowed_types = ["data", "schema"]
        if test_type not in allowed_types:
            parser.error(
                f"Test type {test_type} is not one of allowed types {allowed_types}"
            )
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
            "description": "Check model has tests by type",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
