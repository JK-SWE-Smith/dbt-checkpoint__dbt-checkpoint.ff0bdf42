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


def check_generic_constraints(
    paths: Sequence[str],
    manifest: Dict[str, Any],
    constraints: Sequence[str],
    exclude_pattern: str,
    include_disabled: bool = False,
) -> int:
    paths = get_missing_file_paths(
        paths, manifest, extensions=[".sql"], exclude_pattern=exclude_pattern
    )

    sqls = get_model_sqls(paths, manifest, include_disabled)
    filenames = set(sqls.keys())
    models = get_models(manifest, filenames, include_disabled=include_disabled)
    status_code = 0

    for model in (model for model in models if is_incremental_or_table(model)):
        missing_constraints = missing_generic_constraints(constraints, model)
        if missing_constraints:
            status_code = 1
            print(
                f"{model.model_id}: "
                "Doesn't have necessary generic constraints defined, it's missing:",
                f"{missing_constraints}",
            )
    return status_code


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser, manifest=True, paths=True)
    parser.add_argument(
        "--constraints",
        nargs="+",
        required=True,
        help="Generic constraints to check for (e.g., not_null, unique, primary_key, foreign_key)",
    )
    parser.add_argument(
        "--exclude",
        dest="exclude_pattern",
        type=str,
        default="",
        help="Exclude pattern for files",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        help="Include disabled models",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    status = check_generic_constraints(
        paths=args.paths,
        manifest=manifest,
        constraints=args.constraints,
        exclude_pattern=args.exclude_pattern,
        include_disabled=args.include_disabled,
    )

    return status


if __name__ == "__main__":
    exit(main())
