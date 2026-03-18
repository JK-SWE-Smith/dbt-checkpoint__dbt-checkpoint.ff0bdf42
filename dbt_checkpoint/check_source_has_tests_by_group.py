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


def check_test_cnt(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    test_group: Dict[str, int],
    test_cnt: int,
    include_disabled: bool = False,
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        childs = list(
            get_parent_childs(
                manifest=manifest,
                obj=schema,
                manifest_node="child_map",
                node_types=["test"],
            )
        )

        tests = [test for test in childs if isinstance(test, Test)]
        grouped = groupby(
            sorted(tests, key=lambda x: x.test_name), lambda x: x.test_name
        )
        test_dict = {key: list(value) for key, value in grouped}
        required_test_count = 0
        for test in test_group:
            if test_dict.get(test):
                required_test_count += 1

        if required_test_count < test_cnt:
            print(
                f"{schema.source_name}.{schema.table_name}: "
                f"has only {required_test_count} test(s) from {test_group}.",
            )
            status_code = 1
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--test-cnt",
        type=int,
        help="Minimum number of tests required.",
    )
    parser.add_argument(
        "--tests",
        nargs="+",
        help="List of tests to check.",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled nodes.",
    )

    add_default_args(parser)

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    test_group = {}
    if args.tests:
        for test in args.tests:
            test_group[test] = 1

    test_cnt = args.test_cnt if args.test_cnt else 1

    return check_test_cnt(
        paths=args.paths,
        manifest=manifest,
        test_group=test_group,
        test_cnt=test_cnt,
        include_disabled=args.include_disabled,
    )["status_code"]


if __name__ == "__main__":
    exit(main())
