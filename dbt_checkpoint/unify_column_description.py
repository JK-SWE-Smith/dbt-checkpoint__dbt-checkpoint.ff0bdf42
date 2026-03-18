import argparse
import os
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

import yaml

from dbt_checkpoint.check_column_desc_are_same import get_grouped
from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest


def _replace_desc(path: Path, column_name: str, description: str) -> None:
    file = yaml.safe_load(path.open())
    for model in file.get("models", []):
        for column in model.get("columns", []):
            if column_name == column.get("name"):
                column["description"] = description
    with open(path, "w") as f:
        yaml.dump(file, f, default_flow_style=False, sort_keys=False)
        print(
            f"{path}: replaced description of "
            f"column `{column_name}` for `{description}`"
        )


def replace_column_desc(paths: Sequence[str], ignore: Optional[Sequence[str]]) -> Dict[str, Any]:
    """TODO: Implement this function"""
    # Get grouped columns (columns with same name across models)
    grouped = get_grouped(paths)

    # Convert ignore to a set for faster lookup
    ignore_set = set(ignore) if ignore else set()

    status_code = 0

    # For each column name group
    for column_name, columns in grouped.items():
        # Skip ignored columns
        if column_name in ignore_set:
            continue

        # Get the most common description for this column
        descriptions = [
            col.get("description", "") for col in columns if col.get("description")
        ]
        if not descriptions:
            continue

        # Use the most common description (mode)
        most_common_desc = Counter(descriptions).most_common(1)[0][0]

        # Replace description in all files for this column
        for col in columns:
            path = col.get("path")
            if path:
                _replace_desc(Path(path), column_name, most_common_desc)

    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--ignore",
        nargs="*",
        help="Columns for which do not check whether have a different description.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = replace_column_desc(paths=args.filenames, ignore=args.ignore)
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Unify column descriptions across all models.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
