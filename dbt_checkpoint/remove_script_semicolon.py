import argparse
import os
import time
from typing import Optional, Sequence

from dbt_checkpoint.check_script_semicolon import check_semicolon
from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import JsonOpenError, add_default_args, get_dbt_manifest


def main(argv: Optional[Sequence[str]]=None) -> int:
    """TODO: Implement this function"""
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Could not open manifest: {e}")
        return 1

    tracking = dbtCheckpointTracking()
    with tracking.track():
        return check_semicolon(args, manifest)


if __name__ == "__main__":
    exit(main())
