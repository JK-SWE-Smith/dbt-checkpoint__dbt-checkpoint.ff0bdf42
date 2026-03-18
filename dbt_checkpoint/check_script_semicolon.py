import argparse
import os
import time
from typing import IO, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest, red


def check_semicolon(file_obj: IO[bytes], replace: bool=False) -> int:
    """Check if a file contains a semicolon at the end."""
    # Read the file content
    content = file_obj.read()
    
    # Check if the file ends with a semicolon
    if content.endswith(b';'):
        if replace:
            # Remove the trailing semicolon and write back
            file_obj.seek(0)
            file_obj.truncate()
            # Use rstrip to remove the trailing semicolon(s)
            file_obj.write(content.rstrip(b';'))
        return 1
    
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    args = parser.parse_args(argv)

    status_code = 0
    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    for filename in args.filenames:
        # Read as binary so we can read byte-by-byte
        with open(filename, "rb+") as file_obj:
            status_code_file = check_semicolon(file_obj)
            if status_code_file:
                print(
                    f"{red(filename)}: contains a semicolon at the end. "
                    f"dbt does not support that."
                )
                status_code = status_code_file

    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check the script does not contain a semicolon.",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
