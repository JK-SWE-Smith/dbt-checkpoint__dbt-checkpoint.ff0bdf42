import argparse
import os
import time
from typing import IO, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest, red


def check_semicolon(file_obj: IO[bytes], replace: bool = False) -> int:
    status_code = 0
    try:
        file_obj.seek(-1, os.SEEK_END)
    except OSError:
        return status_code
    last_character = file_obj.read(1)

    while last_character in {b"\n", b"\r"}:
        if file_obj.tell() == 1:
            return status_code

        file_obj.seek(-2, os.SEEK_CUR)
        last_character = file_obj.read(1)

    if last_character == ";":
        if replace:
            file_obj.seek(-1, os.SEEK_CUR)
            file_obj.truncate()
        status_code = 1
    return status_code


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--manifest",
        dest="manifest",
        help="Manifest file",
        type=str,
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace semicolons at the end of the file",
    )
    parser.add_argument(
        "paths",
        help="SQL files to check",
        nargs="*",
    )

    args = parser.parse_args(argv)

    status_code = 0
    paths = args.paths

    if not paths:
        return status_code

    # Get dbt manifest
    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(red(e))
        return 1

    # Tracking
    tracker = dbtCheckpointTracking()
    tracker.track()

    for path in paths:
        with open(path, "rb+") as f:
            if check_semicolon(f, args.replace):
                status_code = 1

    return status_code


if __name__ == "__main__":
    exit(main())
