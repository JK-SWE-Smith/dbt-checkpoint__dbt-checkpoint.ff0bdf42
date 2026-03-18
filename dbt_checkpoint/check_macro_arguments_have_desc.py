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


def check_argument_desc(paths: Sequence[str], manifest: Dict[str, Any]) -> Dict[
    str, Any]:
    """Check macro arguments have description."""
    # Get macros from manifest
    macros = get_macros(manifest=manifest)

    # Get macro SQLs to map macros to their file paths
    macro_sqls = get_macro_sqls(paths=paths, manifest=manifest)

    # Get macro schemas to check argument descriptions
    macro_schemas = get_macro_schemas(
        macro_sqls=macro_sqls, manifest=manifest
    )

    status_code = 0
    errors = []

    # Check each macro schema for argument descriptions
    for macro in macros:
        macro_name = macro.get("name")
        macro_schema = macro_schemas.get(macro_name)
        if macro_schema:
            arguments = macro_schema.get("arguments", [])
            for argument in arguments:
                description = argument.get("description")
                if not description:
                    arg_name = argument.get("name", "unknown")
                    errors.append(
                        f"Macro '{macro_name}' argument '{arg_name}' "
                        f"is missing description."
                    )
                    status_code = 1

    return {"status_code": status_code, "errors": errors}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    hook_properties = check_argument_desc(paths=args.filenames, manifest=manifest)
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the macro arguments have description.",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
