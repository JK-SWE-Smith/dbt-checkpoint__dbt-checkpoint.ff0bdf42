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
    Model,
    ParseJson,
)


def is_equal(constraint:Dict[str, Any], model_constraint:Dict[str, Any]) -> bool:
    for key, value in constraint.items():
        if key not in model_constraint or model_constraint[key] != value:
            return False
    return True


def has_constraints(constraints:Sequence[Dict[str, Any]], model:Model) -> bool:
    model_constraints = model.node.get("constraints", [])
    for constraint in constraints:
        found = False
        for model_constraint in model_constraints:
            found = found or is_equal(constraint, model_constraint)
        if not found:
            return False
    return True


def is_incremental_or_table(model:Model) -> bool:
    materialized = model.node.get("config").get("materialized")
    return (materialized == "table" or materialized == "incremental")


def check_constraints(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    constraints: Sequence[Dict[str, Any]],
    exclude_pattern: str,
    include_disabled: bool = False
) -> int:
    paths = get_missing_file_paths(
        paths, manifest, extensions=[".sql"], exclude_pattern=exclude_pattern
    )

    sqls = get_model_sqls(paths, manifest, include_disabled)
    filenames = set(sqls.keys())
    models = get_models(manifest, filenames, include_disabled=include_disabled)
    status_code = 0

    for model in (model for model in models if is_incremental_or_table(model)):
        if not has_constraints(constraints, model):
            status_code = 1
            print(
                f"{model.model_id}: "
                "Doesn't have necessary constraints defined. Model constraints:",
                f"{model.node.get('constraints')}"
            )
    return status_code


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser, manifest=True, paths=True)
    parser.add_argument(
        "--constraints",
        required=True,
        help="Path to the JSON file containing constraints",
    )
    parser.add_argument(
        "--exclude",
        default="",
        help="Pattern to exclude files",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled models",
    )

    args = parser.parse_args(argv)

    try:
        constraints = JsonOpenError(args.constraints).json
    except (ParseJson, JsonOpenError) as e:
        print(f"Error opening constraints file: {e}")
        return 1

    manifest = get_dbt_manifest(args)

    return check_constraints(
        paths=args.paths,
        manifest=manifest,
        constraints=constraints,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )


if __name__ == "__main__":
    exit(main())
