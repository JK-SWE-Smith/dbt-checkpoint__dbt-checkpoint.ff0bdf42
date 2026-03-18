import argparse
import os
import time
from typing import Any, Dict, Optional, Sequence, Set, Tuple

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_missing_file_paths,
    get_model_sqls,
    get_models,
    get_snapshot_filenames,
    red,
)


def has_properties_file(paths: Sequence[str], manifest: Dict[str, Any],
    include_disabled: bool=False) -> Tuple[int, Set[str]]:
    """Check if models have properties file."""
    # Get all models from the manifest
    models = get_models(manifest, include_disabled)

    # Get model SQL files from the provided paths
    model_sqls = get_model_sqls(paths)

    # Find models that are missing properties
    # A model has properties if it has columns, description, or meta defined
    missing_props = set()

    for model in models:
        # Get the original file path of the model
        model_path = model.get('original_file_path', '')
        
        # Skip if not in the paths we're checking
        if model_path not in model_sqls:
            continue

        # Check if the model has any properties defined
        # Models can have 'columns', 'description', 'meta', 'docs', etc.
        has_columns = bool(model.get('columns'))
        has_description = bool(model.get('description'))
        has_meta = bool(model.get('meta'))
        has_docs = bool(model.get('docs'))

        # If none of the properties are defined, the model is missing its properties file
        if not (has_columns or has_description or has_meta or has_docs):
            missing_props.add(model_path)

    # Return status code and set of missing paths
    if missing_props:
        return 1, missing_props
    return 0, set()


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
    status_code, _ = has_properties_file(
        paths=args.filenames, manifest=manifest, include_disabled=args.include_disabled
    )
    end_time = time.time()
    script_args = vars(args)

    tracker = dbtCheckpointTracking(script_args=script_args)
    tracker.track_hook_event(
        event_name="Hook Executed",
        manifest=manifest,
        event_properties={
            "hook_name": os.path.basename(__file__),
            "description": "Check model has properties file",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
