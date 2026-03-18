import argparse
import os
import time
from typing import Any, Dict, Iterable, Optional, Sequence

from dbt_checkpoint.tracking import dbtCheckpointTracking
from dbt_checkpoint.utils import (
    JsonOpenError,
    add_default_args,
    add_meta_keys_args,
    get_dbt_manifest,
    get_filenames,
    get_missing_file_paths,
    get_model_schemas,
    get_model_sqls,
    get_models,
)


def validate_keys(
    actual: Iterable[str], expected: Iterable[str], allow_extra_keys: bool
) -> bool:
    actual = set(actual)
    expected = set(expected)

    if allow_extra_keys:
        return expected.issubset(actual)
    else:
        return expected == actual


def has_meta_key(paths: Sequence[str], manifest: Dict[str, Any], meta_keys:
    Sequence[str], allow_extra_keys: bool, exclude_pattern: str='',
    include_disabled: bool=False) ->int:
    """TODO: Implement this function"""
    # Get models from manifest based on paths
    models = get_models(
        manifest=manifest,
        paths=paths,
        exclude_pattern=exclude_pattern,
        include_disabled=include_disabled,
    )
    
    # Get schema files and SQL files to validate
    schemas = get_model_schemas(manifest=manifest, paths=paths)
    sqls = get_model_sqls(manifest=manifest, paths=paths)
    
    # Combine all paths to check
    filenames = get_filenames(paths=paths)
    
    # Get missing files that should be checked
    missing = get_missing_file_paths(filenames=filenames, schemas=schemas, sqls=sqls)
    
    # Filter models to only include those that are not missing
    valid_models = [model for model in models if model.get("path") not in missing]
    
    status_code = 0
    for model in valid_models:
        # Get the model's meta dictionary
        model_meta = model.get("meta", {})
        
        # Get the meta keys from the model
        actual_keys = model_meta.keys()
        
        # Validate that the model has the required meta keys
        if not validate_keys(actual_keys, meta_keys, allow_extra_keys):
            print(f"Model {model.get('name')} does not have required meta keys.")
            status_code = 1
    
    return status_code


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = argparse.ArgumentParser()
    add_default_args(parser)
    add_meta_keys_args(parser)
    # Add any additional arguments needed
    parser.add_argument(
        "--allow-extra-keys",
        action="store_true",
        default=False,
        help="Allow extra keys in the meta dictionary.",
    )
    parser.add_argument(
        "--include-disabled",
        action="store_true",
        default=False,
        help="Include disabled models.",
    )

    args = parser.parse_args(argv)

    manifest = get_dbt_manifest(args)

    paths = args.filenames
    if not paths:
        return 0

    return has_meta_key(
        paths=paths,
        manifest=manifest,
        meta_keys=args.meta_keys,
        allow_extra_keys=args.allow_extra_keys,
        exclude_pattern=args.exclude,
        include_disabled=args.include_disabled,
    )


if __name__ == "__main__":
    exit(main())
