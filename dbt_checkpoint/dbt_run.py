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
    """Prepare a dbt command from the given arguments."""
    # Start with the base dbt command
    cmd: List[str] = ["dbt"]

    # Add global flags if provided
    if global_flags:
        cmd.extend(global_flags)

    # Get the dbt command (subcommand) from config, default to "run"
    # The config might contain a 'cmd' key or similar
    dbt_cmd = config.get("cmd", "run")
    cmd.append(dbt_cmd)

    # Handle models - either from the models argument or converted from paths
    if models:
        # Apply prefix and postfix to model names if provided
        if prefix or postfix:
            models = [f"{prefix}{model}{postfix}" for model in models]
        # Add model selection to command
        cmd.append("--select")
        cmd.extend(models)
    elif paths:
        # Convert paths to dbt model selectors
        model_selectors = paths_to_dbt_models(paths)
        if model_selectors:
            cmd.append("--select")
            cmd.extend(model_selectors)

    # Add command-specific flags if provided
    if cmd_flags:
        cmd.extend(cmd_flags)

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
