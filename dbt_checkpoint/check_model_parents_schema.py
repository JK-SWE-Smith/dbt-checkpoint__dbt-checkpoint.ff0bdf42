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


def check_parents_schema(paths: Sequence[str], manifest: Dict[str, Any],
    blacklist: Optional[Sequence[str]], whitelist: Optional[Sequence[str]],
    include_disabled: bool=False) -> int:
    """Check that parent models have the expected schema."""
    # Get models from the paths
    models = get_models(manifest, paths, include_disabled)

    # If no models found, return success
    if not models:
        return 0

    # Get parent-child relationships (parents of each model)
    parent_childs = get_parent_childs(manifest, models, "parents")

    # Convert blacklist/whitelist to sets for efficient lookup
    blacklist_set = set(blacklist) if blacklist else None
    whitelist_set = set(whitelist) if whitelist else None

    # Check each model's parents
    for model, parents in parent_childs.items():
        for parent in parents:
            parent_schema = parent.get("schema")

            # If blacklist is provided, check that parent schema is not in blacklist
            if blacklist_set and parent_schema in blacklist_set:
                print(f"{model.get('unique_id')}: Parent schema '{parent_schema}' is in blacklist")
                return 1

            # If whitelist is provided, check that parent schema is in whitelist
            if whitelist_set and parent_schema not in whitelist_set:
                print(f"{model.get('unique_id')}: Parent schema '{parent_schema}' is not in whitelist")
                return 1

    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    white_black = parser.add_mutually_exclusive_group()

    white_black.add_argument(
        "--whitelist",
        nargs="+",
        help="Whitelisted schemas.",
    )

    white_black.add_argument(
        "--blacklist",
        nargs="+",
        help="Blacklisted schemas.",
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
    status_code = check_parents_schema(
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
