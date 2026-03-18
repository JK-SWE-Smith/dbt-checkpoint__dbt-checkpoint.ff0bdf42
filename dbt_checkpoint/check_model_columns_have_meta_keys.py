import argparse
import os
import time
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Sequence
from typing import Set
from typing import Tuple

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import add_default_args
from dbt_checkpoint.utils import add_meta_keys_args
from dbt_checkpoint.utils import get_dbt_manifest
from dbt_checkpoint.utils import get_filenames
from dbt_checkpoint.utils import get_model_schemas
from dbt_checkpoint.utils import get_model_sqls
from dbt_checkpoint.utils import get_models
from dbt_checkpoint.utils import JsonOpenError
from dbt_checkpoint.utils import red
from dbt_checkpoint.utils import yellow


def validate_meta_keys(
    meta: Sequence[str],
    meta_set: Set[str],
    allow_extra_keys: bool,
    model_name: str,
    column_name: str,
) -> int:
    if allow_extra_keys:
        diff = not meta_set.issubset(meta)
    else:
        diff = not (meta_set == meta)
    if diff:
        missing_keys = [meta_key for meta_key in meta_set if meta_key not in meta]
        extra_keys = [
            extra_meta_key for extra_meta_key in meta if extra_meta_key not in meta_set
        ]
        print(
            f"{red(model_name)}: "
            "following column(s) do not have all of the meta keys "
            "defined and/or unknown keys:\n"
            f"- Column name: {yellow(column_name)}"
        )
        if len(missing_keys) > 0:
            print(f"  Missing keys: {yellow(', '.join(missing_keys))}")
        if not allow_extra_keys and len(extra_keys) > 0:
            print(f"  Unknown extra keys: {yellow(', '.join(extra_keys))}")
        return 0
    return 1


def check_column_has_meta_keys(paths: Sequence[str], manifest: Dict[str,
    Any], meta_keys: Sequence[str], allow_extra_keys: bool,
    include_disabled: bool=False) ->Tuple[int, Dict[str, List[Any]]]:
    # Get models from manifest
    models = get_models(manifest, paths, include_disabled)

    # Convert meta_keys to a set for comparison
    meta_keys_set = set(meta_keys)

    results: Dict[str, List[Any]] = {"errors": []}
    status_code = 1

    # Iterate through all models
    for model in models:
        model_name = model.get("name")
        columns = model.get("columns", [])

        # Check each column for meta keys
        for column in columns:
            column_name = column.get("name")
            column_meta = column.get("meta", {})
            column_meta_keys = set(column_meta.keys())

            # Validate meta keys for this column
            result = validate_meta_keys(
                meta=meta_keys,
                meta_set=column_meta_keys,
                allow_extra_keys=allow_extra_keys,
                model_name=model_name,
                column_name=column_name,
            )

            if result == 0:
                status_code = 0

    return status_code, results


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_meta_keys_args(parser)
    args = parser.parse_args(argv)

    try:
        manifest = get_dbt_manifest(args)
    except JsonOpenError as e:
        print(f"Unable to load manifest file ({e})")
        return 1

    start_time = time.time()
    status_code, _ = check_column_has_meta_keys(
        paths=args.filenames,
        manifest=manifest,
        meta_keys=args.meta_keys,
        allow_extra_keys=args.allow_extra_keys,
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
            "description": "Check model columns have meta keys",
            "status": status_code,
            "execution_time": end_time - start_time,
            "is_pytest": script_args.get("is_test"),
        },
    )

    return status_code


if __name__ == "__main__":
    exit(main())
