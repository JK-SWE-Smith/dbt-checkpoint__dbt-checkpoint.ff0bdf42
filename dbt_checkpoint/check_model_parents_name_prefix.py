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
    get_models,
    get_parent_childs,
)


def check_parents_model_name_prefix(paths: Sequence[str], manifest: Dict[
    str, Any], blacklist: Optional[Sequence[str]], whitelist: Optional[
    Sequence[str]], include_disabled: bool=False) ->int:
    """TODO: Implement this function"""
    # Get all filenames from paths
    filenames = get_filenames(paths)

    # Get models from manifest for these filenames
    models = get_models(manifest, filenames, include_disabled)

    # Determine which prefixes to check against
    # If whitelist is provided, use it; otherwise use blacklist
    prefixes = whitelist if whitelist is not None else blacklist
    if prefixes is None:
        return 0  # Nothing to check

    # Determine if we're using whitelist (must match) or blacklist (must not match)
    is_whitelist = whitelist is not None

    # Get parent-child relationships from manifest
    parent_childs = get_parent_childs(manifest, filenames, include_disabled)

    # Check each parent model name against the prefixes
    for child, parents in parent_childs.items():
        for parent in parents:
            parent_name = parent.get("name", "")

            if is_whitelist:
                # Whitelist: parent name MUST start with at least one prefix
                if not any(parent_name.startswith(prefix) for prefix in prefixes):
                    return 1
            else:
                # Blacklist: parent name must NOT start with any prefix
                if any(parent_name.startswith(prefix) for prefix in prefixes):
                    return 1

    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    white_black = parser.add_mutually_exclusive_group()

    white_black.add_argument(
        "--whitelist",
        nargs="+",
        help="Whitelisted prefixes.",
    )

    white_black.add_argument(
        "--blacklist",
        nargs="+",
        help="Blacklisted prefixes.",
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
    status_code = check_parents_model_name_prefix(
        paths=args.filenames,
        manifest=manifest,
        blacklist=args.blacklist,
        whitelist=args.whitelist,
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
            "description": "Check model parents schema",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
