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
    get_model_schemas,
    get_model_sqls,
    get_models,
    red,
)


def has_description(paths: Sequence[str], manifest: Dict[str, Any],
    exclude_pattern: str, include_disabled: bool=False) -> Dict[str, Any]:
    """Check if models have description."""
    # Get models from paths
    models = get_models(
        manifest=manifest,
        paths=paths,
        exclude_pattern=exclude_pattern,
        include_disabled=include_disabled,
    )

    # Collect paths of models without description
    statuses = []
    for model in models:
        node = model.get("node", {})
        # Check if the model has a description
        description = node.get("description", "")
        if not description:
            statuses.append(model.get("path", ""))

    # If there are models without description, return error
    if statuses:
        return {
            "status_code": 1,
            "message": "Models without description",
            "files": statuses,
        }

    return {"status_code": 0}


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
    hook_properties = has_description(
        paths=args.filenames,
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
            "description": "Check the model has description",
            "status": hook_properties.get("status_code"),
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return hook_properties.get("status_code")  # type: ignore


if __name__ == "__main__":
    exit(main())
