import argparse
import operator
import os
import time
from typing import Any, Dict, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    get_dbt_manifest,
    get_model_sqls,
    get_models,
    get_parent_childs,
)


def check_child_parent_cnt(paths: Sequence[str], manifest: Dict[str, Any],
    required_cnt: Sequence[Dict[str, Any]], include_disabled: bool=False
    ) ->int:
    """Check if models have the required number of parent and child relations."""
    # Get all models from paths
    models = get_models(paths, manifest, include_disabled)
    
    # Get parent-child relationships
    parent_childs = get_parent_childs(models, manifest)
    
    # Check each model
    for model in models:
        # Get parents and childs for this model
        parents = parent_childs.get(model.get("unique_id"), {}).get("parents", [])
        childs = parent_childs.get(model.get("unique_id"), {}).get("childs", [])
        
        parent_cnt = len(parents)
        child_cnt = len(childs)
        
        # Check each required count constraint
        for req in required_cnt:
            operator = req.get("operator")
            req_type = req.get("type")  # "min" or "max"
            dep = req.get("dep")  # "parents" or "childs"
            cnt = req.get("cnt")
            
            # Skip if cnt is None (not specified)
            if cnt is None:
                continue
            
            # Get the appropriate count based on dep
            if dep == "parents":
                current_cnt = parent_cnt
            elif dep == "childs":
                current_cnt = child_cnt
            else:
                continue
            
            # Apply the operator to check the constraint
            # For "min" type: use operator.lt to check if current < cnt (fails if true)
            # For "max" type: use operator.gt to check if current > cnt (fails if true)
            if req_type == "min":
                # If current count is less than required minimum, fail
                if current_cnt < cnt:
                    return 1
            elif req_type == "max":
                # If current count is greater than required maximum, fail
                if current_cnt > cnt:
                    return 1
    
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)

    parser.add_argument(
        "--min-parent-cnt",
        type=int,
        default=0,
        help="Minimal number of parent relations.",
    )

    parser.add_argument(
        "--max-parent-cnt",
        type=int,
        help="Maximal number of parent relations.",
    )

    parser.add_argument(
        "--min-child-cnt",
        type=int,
        default=0,
        help="Minimal number of child relations.",
    )

    parser.add_argument(
        "--max-child-cnt",
        type=int,
        help="Maximal number of child relations.",
    )

    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    required_cnt = [
        {
            "operator": operator.lt,
            "type": "min",
            "dep": "parents",
            "cnt": args.min_parent_cnt,
        },
        {
            "operator": operator.gt,
            "type": "max",
            "dep": "parents",
            "cnt": args.max_parent_cnt,
        },
        {
            "operator": operator.lt,
            "type": "min",
            "dep": "childs",
            "cnt": args.min_child_cnt,
        },
        {
            "operator": operator.gt,
            "type": "max",
            "dep": "childs",
            "cnt": args.max_child_cnt,
        },
    ]
    start_time = time.time()
    status_code = check_child_parent_cnt(
        paths=args.filenames,
        manifest=manifest,
        required_cnt=required_cnt,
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
            "description": "Check model has parents and childs",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
