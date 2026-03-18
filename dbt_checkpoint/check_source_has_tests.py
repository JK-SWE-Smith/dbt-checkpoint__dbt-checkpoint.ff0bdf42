import argparse
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_parent_childs,
    get_source_schemas,
    red,
    yellow,
)


def check_test_cnt(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    test_cnt: int,
    include_disabled: bool = False,
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        tests = list(
            get_parent_childs(
                manifest=manifest,
                obj=schema,
                manifest_node="child_map",
                node_types=["test"],
            )
        )
        source_test_cnt = len(tests)
        if source_test_cnt < test_cnt:
            status_code = 1
            print(
                f"{red(f'{schema.source_name}.{schema.table_name}')}: "
                f"has {yellow(source_test_cnt)} tests, {red(test_cnt)} are required.",
            )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    parser.add_argument(
        "--test-cnt",
        type=int,
        help="Minimum number of tests required for a source.",
        required=True,
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled sources.",
    )
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    return check_test_cnt(
        paths=args.paths,
        manifest=manifest,
        test_cnt=args.test_cnt,
        include_disabled=args.include_disabled,
    )["status_code"]


if __name__ == "__main__":
    exit(main())
