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
    get_source_schemas,
)


def has_labels_key(
    paths: Sequence[str], labels_keys: Sequence[str], include_disabled: bool = False
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        schema_labels = set(schema.source_schema.get("labels", {}).keys())
        table_labels = set(schema.table_schema.get("labels", {}).keys())
        all_labels = schema_labels.union(table_labels)
        diff_labels = set(labels_keys).difference(all_labels)

        if diff_labels:
            status_code = 1
            result = "\n- ".join(list(diff_labels))
            print(
                f"{schema.source_name}.{schema.table_name}: "
                f"does not have some of the labels keys defined:\n- {result}",
            )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    parser.add_argument(
        "--labels-keys",
        nargs="+",
        required=True,
        help="List of required labels keys",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled sources",
    )
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    paths = args.paths

    return has_labels_key(
        paths=paths,
        labels_keys=args.labels_keys,
        include_disabled=args.include_disabled,
    )["status_code"]


if __name__ == "__main__":
    exit(main())
