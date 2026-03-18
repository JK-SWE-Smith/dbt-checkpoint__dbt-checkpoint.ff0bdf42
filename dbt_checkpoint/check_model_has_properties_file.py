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


def has_properties_file(
    paths: Sequence[str], manifest: Dict[str, Any], include_disabled: bool = False
) -> Tuple[int, Set[str]]:
    status_code = 0
    sqls = get_model_sqls(paths, manifest, include_disabled)
    filenames = set(sqls.keys()).difference(get_snapshot_filenames(manifest))

    # get manifest nodes that pre-commit found as changed
    models = get_models(manifest, filenames, include_disabled=include_disabled)
    # convert to sets
    in_models = {model.filename for model in models if model.node.get("patch_path")}
    missing = filenames.difference(in_models)

    for model in missing:
        status_code = 1
        print(
            f"{red(sqls.get(model))}: "
            f"does not have model properties defined in any .yml file.",
        )
    return status_code, missing


def main(argv: Optional[Sequence[str]]=None) ->int:
    parser = argparse.ArgumentParser()
    parser = add_default_args(parser)
    args = parser.parse_args(argv)

    tracking = dbtCheckpointTracking()

    manifest = get_dbt_manifest(args)

    paths = get_missing_file_paths(args)

    status_code, _ = has_properties_file(
        paths,
        manifest,
        include_disabled=args.include_disabled,
    )

    tracking.track()

    return status_code


if __name__ == "__main__":
    exit(main())
