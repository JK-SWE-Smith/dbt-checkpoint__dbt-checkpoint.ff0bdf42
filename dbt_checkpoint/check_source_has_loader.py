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
    red,
)


def has_loader(paths: Sequence[str], include_disabled: bool = False) -> Dict[str, Any]:
    status_code = 0
    ymls = [Path(path) for path in paths]

    # if user added schema but did not rerun
    schemas = get_source_schemas(ymls, include_disabled=include_disabled)

    for schema in schemas:
        if not schema.source_schema.get("loader"):
            status_code = 1
            print(
                f"{red(f'{schema.source_name}.{schema.table_name}')}: "
                f"does not have defined loader.",
            )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser, manifest=True)
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        default=False,
        help="Include disabled sources",
    )
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    paths = args.paths if hasattr(args, "paths") else []
    result = has_loader(paths, include_disabled=args.include_disabled)

    return result.get("status_code", 1)


if __name__ == "__main__":
    exit(main())
