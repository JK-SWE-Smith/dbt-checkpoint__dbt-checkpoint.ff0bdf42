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
    get_missing_file_paths,
    get_models,
    get_parent_childs,
)


def check_parents_database(paths: Sequence[str], manifest: Dict[str, Any],
    blacklist: Optional[Sequence[str]], whitelist: Optional[Sequence[str]],
    exclude_pattern: str, include_disabled: bool=False) -> int:
    """Check parent models database."""
    # Get filenames to check
    filenames = get_filenames(paths, exclude_pattern)

    if not filenames:
        return 0

    # Get parent-childs for the given files
    parent_childs = get_parent_childs(
        manifest=manifest,
        filenames=filenames,
        node_types=["model"],
        include_disabled=include_disabled,
    )

    # Convert blacklist/whitelist to sets for efficient lookup
    blacklist_set = set(blacklist) if blacklist else None
    whitelist_set = set(whitelist) if whitelist else None

    status_code = 0
    # Check each parent-child relationship
    for child, parents in parent_childs.items():
        for parent in parents:
            parent_database = parent.get("database")

            if whitelist_set is not None:
                # Whitelist mode: parent database must be in whitelist
                if parent_database not in whitelist_set:
                    print(
                        f"Model {child} has parent {parent.get('name')} "
                        f"with database '{parent_database}' "
                        f"not in whitelist: {whitelist_set}"
                    )
                    status_code = 1
            elif blacklist_set is not None:
                # Blacklist mode: parent database must not be in blacklist
                if parent_database in blacklist_set:
                    print(
                        f"Model {child} has parent {parent.get('name')} "
                        f"with database '{parent_database}' "
                        f"in blacklist: {blacklist_set}"
                    )
                    status_code = 1

    return status_code


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    white_black = parser.add_mutually_exclusive_group()

    white_black.add_argument(
        "--whitelist",
        nargs="+",
        help="Whitelisted databases.",
    )

    white_black.add_argument(
        "--blacklist",
        nargs="+",
        help="Blacklisted databases.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    if not (args.blacklist or args.whitelist):
        print("Please specify at least one `--blacklist` or `--whitelist` option.")
        return 1

    start_time = time.time()
    status_code = check_parents_database(
        paths=args.filenames,
        manifest=manifest,
        blacklist=args.whitelist,
        whitelist=args.blacklist,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check model parents database",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
