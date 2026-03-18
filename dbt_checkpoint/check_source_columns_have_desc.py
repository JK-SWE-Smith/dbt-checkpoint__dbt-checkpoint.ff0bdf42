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


def check_column_desc(
    paths: Sequence[str], include_disabled: bool = False
) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        missing_cols = {
            col.get("name")
            for col in schema.table_schema.get("columns", [])
            if not col.get("description")
        }
        if missing_cols and all(missing_cols):
            status_code = 1
            result = "\n- ".join(list(missing_cols))  # pragma: no mutate
            print(
                f"{schema.source_name}.{schema.table_name}: "
                f"following columns are missing description:\n- {result}",
            )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(
        parser,
        enable_ignore_glob=True,
        enable_exclude_glob=True,
    )
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    tracking = dbtCheckpointTracking()

    status_code = check_column_desc(
        paths=args.paths,
        include_disabled=args.enable_ignore_glob,
    )

    tracking.track()

    return status_code


if __name__ == "__main__":
    exit(main())
