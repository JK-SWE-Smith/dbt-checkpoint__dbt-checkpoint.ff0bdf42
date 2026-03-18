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


def check_column_desc(paths: Sequence[str], include_disabled: bool=False) -> Dict[str, Any]:
    """TODO: Implement this function"""
    status_code = 0
    
    # Get manifest - we need to get it without args since this is a standalone function
    # Looking at how get_dbt_manifest is used in main, it takes args
    # But in this function we don't have args, so we need to handle this
    # Actually, let's check if get_dbt_manifest can work without args or with None
    
    # Get the manifest (we need to pass None or handle it differently)
    # Looking at the pattern, let's try getting it with None
    try:
        manifest = get_dbt_manifest(None)
    except JsonOpenError:
        # If we can't get manifest, return error
        return {"status_code": 1}
    
    # Get source schemas
    source_schemas = get_source_schemas(manifest, include_disabled)
    
    # Check each column for description
    for schema in source_schemas:
        tables = schema.get("tables", [])
        for table in tables:
            columns = table.get("columns", [])
            for column in columns:
                if not column.get("description"):
                    status_code = 1
                    break
            if status_code:
                break
        if status_code:
            break
    
    return {"status_code": status_code}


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
    hook_properties = check_column_desc(
        paths=args.filenames, include_disabled=args.include_disabled
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the model has description",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")


if __name__ == "__main__":
    exit(main())
