import argparse
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Sequence

from dbt_checkpoint.utils import add_config_args
from dbt_checkpoint.utils import add_dbt_cmd_args
from dbt_checkpoint.utils import extend_dbt_project_dir_flag
from dbt_checkpoint.utils import get_config_file
from dbt_checkpoint.utils import get_flags
from dbt_checkpoint.utils import run_dbt_cmd


def prepare_cmd(global_flags: Optional[Sequence[str]]=None, cmd_flags:
    Optional[Sequence[str]]=None, config: Dict[str, Any]={}) ->List[str]:
    """TODO: Implement this function"""
    # Get the dbt command from config (e.g., 'run', 'test', 'docs generate')
    cmd = get_flags(config)
    
    # Build the command list
    result = [cmd]
    
    # Add global flags if provided
    if global_flags:
        result.extend(global_flags)
    
    # Add command-specific flags if provided
    if cmd_flags:
        result.extend(cmd_flags)
    
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    add_dbt_cmd_args(parser)
    add_config_args(parser)

    args = parser.parse_args(argv)
    config = get_config_file(args.config)

    cmd = prepare_cmd(args.global_flags, args.cmd_flags, config)
    return run_dbt_cmd(cmd)


if __name__ == "__main__":
    exit(main())
