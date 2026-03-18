import argparse
import os
import time
from typing import Any
from typing import Dict
from typing import Optional
from typing import Sequence
from typing import Set

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import add_default_args
from dbt_checkpoint.utils import get_dbt_manifest
from dbt_checkpoint.utils import get_missing_file_paths
from dbt_checkpoint.utils import get_model_sqls
from dbt_checkpoint.utils import get_models
from dbt_checkpoint.utils import JsonOpenError
from dbt_checkpoint.utils import Model


def is_incremental_or_table(model: Model) -> bool:
    materialized = model.node.get("config").get("materialized")
    return materialized == "table" or materialized == "incremental"


def extract_constraint_types(model_constraints: Sequence[Dict[str, Any]]) -> Set[str]:
    return set(constraint.get("type", None) for constraint in model_constraints)


def missing_generic_constraints(constraints: Sequence[str], model: Model) -> Set[str]:
    model_constraints = model.node.get("constraints", [])
    generic_constraints = extract_constraint_types(model_constraints)
    return set(constraints) - generic_constraints


def check_generic_constraints(paths: Sequence[str], manifest: Dict[str, Any],
    constraints: Sequence[str], exclude_pattern: str, include_disabled:
    bool=False) -> int:
    """Check that models have generic constraints defined."""
    # Get models from manifest, filtered by paths and include_disabled
    models = get_models(
        manifest=manifest,
        paths=paths,
        exclude_pattern=exclude_pattern,
        include_disabled=include_disabled,
    )

    # Check each model for required constraints
    for model in models:
        missing = missing_generic_constraints(constraints, model)
        if missing:
            print(
                f"{model.node.get('schema')}.{model.node.get('name')} "
                f"is missing constraints: {', '.join(sorted(missing))}"
            )
            return 1

    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:

    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--constraints",
        metavar="<constraint>",
        required=True,
        nargs="+",
        type=str,
        help="Set a list of constraint types to validate (e.g.: primary_key unique)",
    )
    try:
        args = parser.parse_args(argv)
    except Exception as e:
        print(f"Error parsing arguments: ({e})")
        return 1

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    status_code = check_generic_constraints(
        paths=args.filenames,
        manifest=manifest,
        constraints=args.constraints,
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
            "description": "Check model has generic constraints",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
