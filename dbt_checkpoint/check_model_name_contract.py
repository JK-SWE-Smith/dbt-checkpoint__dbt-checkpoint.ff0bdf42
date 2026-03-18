import argparse
import os
import re
import time
from typing import Any
from typing import Dict
from typing import Optional
from typing import Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import add_default_args
from dbt_checkpoint.utils import get_dbt_manifest
from dbt_checkpoint.utils import get_filenames
from dbt_checkpoint.utils import get_missing_file_paths
from dbt_checkpoint.utils import get_models
from dbt_checkpoint.utils import JsonOpenError


def check_model_name_contract(paths: Sequence[str], pattern: str, manifest:
    Dict[str, Any], exclude_pattern: str, include_disabled: bool=False) ->int:
    """TODO: Implement this function"""
    # Compile the regex pattern
    regex = re.compile(pattern)
    exclude_regex = re.compile(exclude_pattern) if exclude_pattern else None

    # Get models from manifest
    models = get_models(manifest, include_disabled=include_disabled)

    # Check each model
    status_code = 0
    for model in models:
        model_name = model.get("name")

        # Check if model name matches the pattern
        if not regex.match(model_name):
            status_code = 1
            print(f"Model {model_name} does not match pattern {pattern}")
            continue

        # Check if model name matches exclude pattern
        if exclude_regex and exclude_regex.match(model_name):
            continue

    return status_code


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--pattern",
        type=str,
        required=True,
        help="Regex pattern to match model names.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    status_code = check_model_name_contract(
        paths=args.filenames,
        pattern=args.pattern,
        manifest=manifest,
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
            "description": "Check model name contract",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
