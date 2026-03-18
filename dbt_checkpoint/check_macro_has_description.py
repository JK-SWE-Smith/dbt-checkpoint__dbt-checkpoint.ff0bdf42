import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_filenames,
    get_macro_schemas,
    get_macro_sqls,
    get_macros,
    get_missing_file_paths,
    red,
)


def has_description(
    paths: Sequence[str], manifest: Dict[str, Any], exclude_pattern: str
) -> Dict[str, Any]:
    paths = get_missing_file_paths(paths, manifest, exclude_pattern=exclude_pattern)
    status_code = 0
    ymls = get_filenames(paths, [".yml", ".yaml"])
    sqls = get_macro_sqls(paths, manifest)
    filenames = set(sqls.keys())

    # get manifest macros that pre-commit found as changed
    macros = get_macros(manifest, filenames)
    # if user added schema but did not rerun the macro
    schemas = get_macro_schemas(list(ymls.values()), filenames)
    # convert to sets
    in_macros = {macro.filename for macro in macros if macro.macro.get("description")}
    in_schemas = {
        schema.macro_name for schema in schemas if schema.schema.get("description")
    }
    missing = filenames.difference(in_macros, in_schemas)

    for macro in missing:
        status_code = 1
        print(
            f"{red(sqls.get(macro))}: "
            f"does not have defined description or properties file is missing.",
        )
    return {"status_code": status_code}


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    result = has_description(
        paths=args.paths,
        manifest=manifest,
        exclude_pattern=args.exclude,
    )

    return result.get("status_code", 1)


if __name__ == "__main__":
    exit(main())
