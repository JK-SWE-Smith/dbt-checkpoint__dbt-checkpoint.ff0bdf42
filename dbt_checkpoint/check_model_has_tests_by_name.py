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


def check_test_cnt(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    required_tests: Dict[str, int],
    exclude_pattern: str,
    include_disabled: bool = False,
) -> int:
    paths = get_missing_file_paths(
        paths, manifest, extensions=[".sql"], exclude_pattern=exclude_pattern
    )
    status_code = 0
    sqls = get_model_sqls(paths, manifest, include_disabled)
    filenames = set(sqls.keys())

    # get manifest nodes that pre-commit found as changed
    models = get_models(manifest, filenames, include_disabled=include_disabled)

    for model in models:
        childs = list(
            get_parent_childs(
                manifest=manifest,
                obj=model,
                manifest_node="child_map",
                node_types=["test"],
            )
        )
        tests = [test for test in childs if isinstance(test, Test)]
        grouped = groupby(
            sorted(tests, key=lambda x: x.test_name), lambda x: x.test_name
        )
        test_dict = {key: list(value) for key, value in grouped}
        for required_test, required_cnt in required_tests.items():
            test = test_dict.get(required_test, [])
            test_cnt = len(test)
            if not test or required_cnt > test_cnt:
                status_code = 1
                print(
                    f"{model.model_name}: "
                    f"has only {test_cnt} {required_test} tests, but "
                    f"{required_cnt} are required.",
                )
    return status_code


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--paths",
        default=None,
        help="Paths to check",
    )
    parser.add_argument(
        "--exclude",
        default="",
        help="Exclude pattern for paths",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled models",
    )
    parser.add_argument(
        "--required-tests",
        default="unique,not_null",
        help="Comma-separated list of required tests",
    )

    args = parser.parse_args(argv)

    # Parse required_tests into a dictionary
    # Format: test_name:count (e.g., "unique:1,not_null:2")
    required_tests: Dict[str, int] = {}
    for test in args.required_tests.split(","):
        if ":" in test:
            test_name, count = test.split(":")
            required_tests[test_name] = int(count)
        else:
            required_tests[test] = 1  # Default to 1 if no count specified

    # Get manifest
    manifest = get_dbt_manifest()

    # Get paths
    paths = args.paths.split(",") if args.paths else None

    # Call check_test_cnt
    status_code = check_test_cnt(
        paths=paths,
        manifest=manifest,
        required_tests=required_tests,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )

    return status_code


if __name__ == "__main__":
    exit(main())
