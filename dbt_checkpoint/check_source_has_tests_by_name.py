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
    """Check that sources have a number of tests by test name."""
    # Get parent-child relationships for the given paths
    parent_childs = get_parent_childs(paths, manifest)
    
    # Get source schemas from manifest
    sources = get_source_schemas(manifest)
    
    all_checks = []
    for parent, children in parent_childs.items():
        for child in children:
            # Only process source nodes
            if child.get("resource_type") != "source":
                continue
            
            # Get source and table names
            source_name = child.get("source_name")
            table_name = child.get("name")
            
            # Get tests for this source table
            test_list = []
            if source_name in sources and table_name in sources[source_name]:
                source_data = sources[source_name][table_name]
                test_list = source_data.get("tests", [])
            
            # Filter out disabled tests if needed
            if not include_disabled:
                test_list = [t for t in test_list if not t.get("disabled", False)]
            
            # Check each required test count
            for test_name, required_count in required_tests.items():
                # Count tests with this name
                actual_count = sum(1 for t in test_list if t.get("name") == test_name)
                
                all_checks.append(
                    {
                        "source_name": source_name,
                        "table_name": table_name,
                        "test_name": test_name,
                        "required_count": required_count,
                        "actual_count": actual_count,
                    }
                )
    
    # Determine if all checks passed
    failed_checks = [
        check
        for check in all_checks
        if check["actual_count"] < check["required_count"]
    ]
    
    status_code = 0 if not failed_checks else 1
    
    return {"status_code": status_code, "all_checks": all_checks, "failed_checks": failed_checks}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser, manifest=True)
    parser.add_argument(
        "--required-tests",
        dest="required_tests",
        type=str,
        help="Comma separated list of test names with required count, e.g. --required-tests not_null=1,unique=1",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        dest="include_disabled",
        help="Include disabled nodes",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    required_tests = {}
    if args.required_tests:
        for test in args.required_tests.split(","):
            test_name, count = test.split("=")
            required_tests[test_name] = int(count)

    result = check_test_cnt(
        paths=args.paths,
        manifest=manifest,
        required_tests=required_tests,
        include_disabled=args.include_disabled,
    )

    return result["status_code"]


if __name__ == "__main__":
    exit(main())
