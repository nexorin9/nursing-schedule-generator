"""CLI main entry point for nursing schedule generator."""

import click
import sys
from pathlib import Path

__version__ = "0.1.0"

# 全局调试标志
DEBUG_MODE = False


@click.group()
@click.version_option(version=__version__, prog_name="nursing-schedule")
@click.help_option("--help", "-h")
@click.option("--debug", is_flag=True, help="开启调试模式，输出详细日志")
def cli(debug):
    """护理执行时间表生成器

    将护理交班时间表作为约束、长期医嘱间隔作为优化目标，
    用约束求解器自动生成符合交班习惯的执行时间表。
    """
    global DEBUG_MODE
    DEBUG_MODE = debug
    if debug:
        from utils.logging import setup_logging
        setup_logging(level="DEBUG")


# 注册子命令
from cli.commands.generate import generate
from cli.commands.validate import validate
from cli.commands.show_schedule import show_schedule
from cli.commands.export_csv import export_csv
from cli.commands.conflict_report import conflict_report
from cli.commands.schedule_inspector import schedule_inspector
from cli.commands.config_init import config_init
from cli.commands.completions import completions
cli.add_command(generate)
cli.add_command(validate)
cli.add_command(show_schedule)
cli.add_command(export_csv)
cli.add_command(conflict_report)
cli.add_command(schedule_inspector)
cli.add_command(config_init)
cli.add_command(completions)


def main():
    """Entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()