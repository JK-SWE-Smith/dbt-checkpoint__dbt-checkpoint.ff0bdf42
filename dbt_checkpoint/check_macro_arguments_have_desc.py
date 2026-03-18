import argparse
import itertools
import os
import time
from typing import Any, Dict, Optional, Sequence, Set

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    Macro,
    MacroSchema,
    add_default_args,
    get_dbt_manifest,
    get_filenames,
    get_macro_schemas,
    get_macro_sqls,
    get_macros,
    red,
    yellow,
)


def check_argument_desc(
    paths: Sequence[str], manifest: Dict[str, Any]
) -> Dict[str, Any]:
    status_code = 0
    ymls = get_filenames(paths, [".yml", ".yaml"])
    sqls = get_macro_sqls(paths, manifest)
    filenames = set(sqls.keys())

    # get manifest macros that pre-commit found as changed
    macros = get_macros(manifest, filenames)
    # if user added schema but did not rerun the macro
    schemas = get_macro_schemas(list(ymls.values()), filenames)
    missing: Dict[str, Set[str]] = {}

    for item in itertools.chain(macros, schemas):
        missing_args = set()  # pragma: no mutate
        if isinstance(item, MacroSchema):
            macro_name = item.macro_name
            missing_args = {
                key.get("name")
                for key in item.schema.get("arguments", [])
                if not key.get("description")
            }
        # Macro
        elif isinstance(item, Macro):
            macro_name = item.filename
            missing_args = {
                arg.get("name")
                for arg in item.macro.get("arguments", [])
                if not arg.get("description")
            }
        else:
            continue
        seen = missing.get(macro_name)
        if seen:
            if not missing_args:
                missing[macro_name] = set()  # pragma: no mutate
            else:
                missing[macro_name] = seen.union(missing_args)
        elif missing_args:
            missing[macro_name] = missing_args

    for macro, arguments in missing.items():
        if arguments:
            status_code = 1
            result = "\n- ".join(list(arguments))  # pragma: no mutate
            print(
                f"{red(sqls.get(macro))}: "
                f"following arguments are missing description:\n- {yellow(result)}",
            )
    return {"status_code": status_code, "missing": missing}


def main(argv: Optional[Sequence[str]]=None) ->int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    try:
        check_result = check_argument_desc(args.paths, manifest)
        status_code = check_result.get("status_code", 0)
    except Exception:
        status_code = 1
        raise
    finally:
        tracking = dbtCheckpointTracking()
        tracking.track()

    return status_code


if __name__ == "__main__":
    exit(main())
