import argparse
import operator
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
)


def check_child_parent_cnt(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    required_cnt: Sequence[Dict[str, Any]],
    include_disabled: bool = False,
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        childs = list(
            get_parent_childs(
                manifest=manifest,
                obj=schema,
                manifest_node="child_map",
                node_types=["model"],
            )
        )
        real_value = len(childs)
        for required in required_cnt:
            req_cnt = required.get("cnt")
            req_operator = required.get("operator", operator.lt)
            req_type = required.get("type")  # pragma: no mutate
            if req_cnt and req_operator(real_value, req_cnt):
                status_code = 1
                print(
                    f"{schema.source_name}.{schema.table_name}: "
                    f"has {real_value} {req_type}, but {req_type} {req_cnt}"
                    f"is/are required.",
                )

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)

    parser.add_argument(
        "--required-cnt",
        type=int,
        help="Minimum number of parents/children required.",
    )
    parser.add_argument(
        "--operator",
        choices=["lt", "le", "eq", "ge", "gt"],
        default="lt",
        help="Operator to compare the count with.",
    )
    parser.add_argument(
        "--type",
        choices=["parents", "children"],
        default="parents",
        help="Type of relationship to check.",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled nodes.",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    operators = {
        "lt": operator.lt,
        "le": operator.le,
        "eq": operator.eq,
        "ge": operator.ge,
        "gt": operator.gt,
    }

    required_cnt = [
        {
            "cnt": args.required_cnt,
            "operator": operators.get(args.operator, operator.lt),
            "type": args.type,
        }
    ]

    status_code = check_child_parent_cnt(
        paths=args.paths,
        manifest=manifest,
        required_cnt=required_cnt,
        include_disabled=args.include_disabled,
    )

    return status_code.get("status_code", 1)


if __name__ == "__main__":
    exit(main())
