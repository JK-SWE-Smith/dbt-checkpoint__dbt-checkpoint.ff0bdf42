import argparse
import os
import time
from itertools import groupby
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    ParseDict,
    Test,
    add_default_args,
    get_dbt_manifest,
    get_parent_childs,
    get_source_schemas,
)


def check_test_cnt(paths: Sequence[str], manifest: Dict[str, Any],
    required_tests: Dict[str, int], include_disabled: bool=False) -> Dict[
    str, Any]:
    """Check that sources have a number of tests by test type."""
    
    # Get parent-child relationships for the given paths
    parent_childs = get_parent_childs(
        paths=paths,
        manifest=manifest,
        include_disabled=include_disabled,
    )
    
    # Results tracking
    errors = []
    status_code = 0
    
    # Get source schemas to find test information
    sources = list(parent_childs.keys())
    if not sources:
        return {"status_code": status_code, "errors": errors}
    
    schema = get_source_schemas(
        manifest=manifest,
        sources=sources,
    )
    
    # For each source, check test counts
    for parent, children in parent_childs.items():
        # Get tests for this source
        source_tests = schema.get(parent, {})
        
        # Count tests by type
        data_test_cnt = 0
        schema_test_cnt = 0
        
        # Check tests on the source itself (not columns)
        if "" in source_tests:
            for test in source_tests.get("", {}).get("tests", []):
                test_type = test.get("type", "data") if isinstance(test, dict) else "data"
                if test_type == "schema":
                    schema_test_cnt += 1
                else:
                    data_test_cnt += 1
        
        # Check tests on columns
        for child in children:
            child_tests = source_tests.get(child, {}).get("tests", [])
            for test in child_tests:
                test_type = test.get("type", "data") if isinstance(test, dict) else "data"
                if test_type == "schema":
                    schema_test_cnt += 1
                else:
                    data_test_cnt += 1
        
        # Check against required counts
        for test_type, required_cnt in required_tests.items():
            actual_cnt = data_test_cnt if test_type == "data" else schema_test_cnt
            if actual_cnt < required_cnt:
                errors.append(
                    f"Source {parent} has {actual_cnt} {test_type} tests, "
                    f"required {required_cnt}"
                )
                status_code = 1
    
    return {"status_code": status_code, "errors": errors}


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
        "(do not put spaces before or after the = sign).",
        action=ParseDict,
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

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

    start_time = time.time()
    hook_properties = check_test_cnt(
        paths=args.filenames,
        manifest=manifest,
        required_tests=required_tests,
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
            "description": "Check the source has a number of tests by test type.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
