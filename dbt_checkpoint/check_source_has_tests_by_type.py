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


def check_test_cnt(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    required_tests: Dict[str, int],
    include_disabled: bool = False,
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        childs = get_parent_childs(
            manifest=manifest,
            obj=schema,
            manifest_node="child_map",
            node_types=["test"],
        )
        tests = [test for test in childs if isinstance(test, Test)]
        grouped = groupby(
            sorted(tests, key=lambda x: x.test_type), lambda x: x.test_type
        )
        test_dict = {key: list(value) for key, value in grouped}
        for required_test, required_cnt in required_tests.items():
            test = test_dict.get(required_test, [])
            test_cnt = len(test)
            if not test or required_cnt > test_cnt:
                status_code = 1
                print(
                    f"{schema.source_name}.{schema.table_name}: "
                    f"has only {test_cnt} {required_test} tests, but "
                    f"{required_cnt} are required.",
                )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser, manifest=True)
    parser.add_argument(
        "--required-tests",
        dest="required_tests",
        type=str,
        help="Comma-separated list of required test types with counts (e.g., unique:1,not_null:1)",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled tests in the check",
    )

    args = parser.parse_args(argv)

    # Parse required_tests from string format
    required_tests = {}
    if args.required_tests:
        for test_spec in args.required_tests.split(","):
            test_type, count = test_spec.split(":")
            required_tests[test_type] = int(count)

    # Get manifest
    manifest = get_dbt_manifest(args)

    # Run the check
    result = check_test_cnt(
        paths=args.paths,
        manifest=manifest,
        required_tests=required_tests,
        include_disabled=args.include_disabled,
    )

    return result["status_code"]


if __name__ == "__main__":
    exit(main())
