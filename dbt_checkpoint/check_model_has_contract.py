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


def check_contract(paths: Sequence[str], manifest: Dict[str, Any],
    exclude_pattern: str, include_disabled: bool=False) -> int:
    """Check that models have contracts defined."""
    # Get models from manifest
    models = get_models(
        manifest=manifest,
        paths=paths,
        exclude_pattern=exclude_pattern,
        include_disabled=include_disabled,
    )

    # Check each model for contract
    status_code = 0
    for model in models:
        # Get the model node from manifest
        model_node = manifest["nodes"].get(model)
        if model_node is None:
            continue

        # Check if contract is defined
        # In dbt, contract can be defined in the 'contract' key of the model config
        contract = model_node.get("config", {}).get("contract")

        # Also check for constraints which can indicate a contract
        constraints = model_node.get("config", {}).get("constraints", [])

        if not contract and not constraints:
            print(f"Model {model} does not have a contract defined")
            status_code = 1

    return status_code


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
    status_code = check_contract(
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
            "description": "Check model has contract",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
