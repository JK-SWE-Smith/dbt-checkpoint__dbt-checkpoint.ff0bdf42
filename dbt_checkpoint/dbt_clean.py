import argparse
import os
import time
from typing import Any, Dict, List, Optional, Sequence

from dbt_checkpoint.utils import (
    add_config_args,
    add_dbt_cmd_args,
    extend_dbt_project_dir_flag,
    get_config_file,
    get_flags,
    run_dbt_cmd,
)


def prepare_cmd(global_flags: Optional[Sequence[str]]=None, cmd_flags:
    Optional[Sequence[str]]=None, config: Dict[str, Any]={}) ->List[str]:
    """TODO: Implement this function"""
    cmd = ["dbt"]

    # Add global flags
    if global_flags:
        cmd.extend(global_flags)

    # Get the dbt command from config (e.g., 'run', 'test', 'docs generate')
    dbt_cmd = get_flags(config)
    if dbt_cmd:
        cmd.append(dbt_cmd)

    # Add command flags
    if cmd_flags:
        cmd.extend(cmd_flags)

    return cmd


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_dbt_cmd_args(parser)
    add_config_args(parser)

    args = parser.parse_args(argv)
    dbt_checkpoint_config = get_config_file(args.config)

    cmd = prepare_cmd(args.global_flags, args.cmd_flags, dbt_checkpoint_config)
    return run_dbt_cmd(cmd)


if __name__ == "__main__":
    exit(main())
