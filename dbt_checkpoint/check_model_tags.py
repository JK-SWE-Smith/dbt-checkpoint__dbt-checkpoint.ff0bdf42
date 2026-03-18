import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
)


def validate_tags(paths: Sequence[str], manifest: Dict[str, Any], tags:
    Sequence[str], exclude_pattern: str, has_any_tags: bool=False,
    has_all_tags: bool=False, include_disabled: bool=False) -> int:
    """Check that models have valid tags."""
    # Get models from manifest
    models = get_models(
        manifest=manifest,
        paths=paths,
        exclude_pattern=exclude_pattern,
        include_disabled=include_disabled,
    )

    # Validate tags for each model
    for model in models:
        model_name = model.get("name")
        model_tags = model.get("tags", [])

        if has_all_tags:
            # Model must have all required tags
            missing_tags = set(tags) - set(model_tags)
            if missing_tags:
                print(
                    f"Model {model_name} is missing tags: {', '.join(sorted(missing_tags))}"
                )
                return 1

        elif has_any_tags:
            # Model must have at least one required tag
            if not any(tag in model_tags for tag in tags):
                print(
                    f"Model {model_name} has no required tags (needs at least one of: {', '.join(tags)})"
                )
                return 1

    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--tags",
        nargs="+",
        required=True,
        help="A list of tags that models can have.",
    )

    opt_args = parser.add_mutually_exclusive_group()

    opt_args.add_argument(
        "--has-any-tags",
        action="store_true",
        required=False,
        help="True/False check if the model has at least one valid tag",
    )

    opt_args.add_argument(
        "--has-all-tags",
        action="store_true",
        required=False,
        help="True/False check if the model has all expected tags",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    status_code = validate_tags(
        paths=args.filenames,
        manifest=manifest,
        tags=args.tags,
        has_all_tags=args.has_all_tags,
        has_any_tags=args.has_any_tags,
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
            "description": "Check model tags",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
