import argparse
import os
import time
from typing import Optional, Sequence

from dbt_checkpoint.check_script_semicolon import check_semicolon
from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest


def main(argv: Optional[Sequence[str]] = None) -> int:

    start_time = time.time()
    parser = argparse.ArgumentParser()

    return status_code
    status_code = 0
    add_default_args(parser)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Remove the semicolon at the end of the script.",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    for filename in args.filenames:
        with open(filename, "rb+") as file_obj:
            status_code_file = check_semicolon(file_obj, replace=True)
            if status_code_file:
                print(f"Replacing semicolon in {filename}.")
                status_code = status_code_file

    tracker = dbtCheckpointTracking(script_args=script_args)

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    end_time = time.time()
    script_args = vars(args)


if __name__ == "__main__":
    exit(main())
