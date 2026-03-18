import argparse
import os
import time
from typing import Any, Dict, List, Optional, Sequence

from dbt_checkpoint.utils import (
    add_config_args,
    add_dbt_cmd_args,
    add_dbt_cmd_model_args,
    add_filenames_args,
    extend_dbt_project_dir_flag,
    get_config_file,
    get_flags,
    paths_to_dbt_models,
    run_dbt_cmd,
)


def prepare_cmd(paths: Sequence[str], global_flags: Optional[Sequence[str]]
    =None, cmd_flags: Optional[Sequence[str]]=None, prefix: str='', postfix:
    str='', models: Optional[Sequence[str]]=None, config: Dict[str, Any]={}
    ) ->List[str]:
    # Convert paths to dbt models if paths are provided
    if paths:
        model_names = paths_to_dbt_models(paths)
    else:
        model_names = []

    # Combine models from args with models from paths
    if models:
        all_models = list(models) + list(model_names)
    else:
        all_models = list(model_names)

    # Apply prefix and postfix to model names
    if all_models:
        all_models = [f"{prefix}{model}{postfix}" for model in all_models]

    # Build the command list
    cmd = []

    # Add global flags
    if global_flags:
        cmd.extend(global_flags)

    # Add command flags
    if cmd_flags:
        cmd.extend(cmd_flags)

    # Add models
    if all_models:
        cmd.extend(["--models"])
        cmd.extend(all_models)

    return cmd


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_filenames_args(parser)
    add_dbt_cmd_args(parser)
    add_dbt_cmd_model_args(parser)
    add_config_args(parser)

    args = parser.parse_args(argv)
    config = get_config_file(args.config)

    cmd = prepare_cmd(
        args.filenames,
        args.global_flags,
        args.cmd_flags,
        args.model_prefix,
        args.model_postfix,
        args.models,
        config
    )
    return run_dbt_cmd(cmd)


if __name__ == "__main__":
    exit(main())
