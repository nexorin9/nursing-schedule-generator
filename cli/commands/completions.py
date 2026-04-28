"""CLI completions command - generate shell completion scripts."""

import click
import os


BASH_COMPLETION = '''#!/bin/bash
# Bash completion for nursing-schedule

_nursing_schedule_completion() {
    local cur prev opts
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    # Main commands
    opts="generate validate show-schedule export-csv conflict-report schedule-inspector config-init completions"

    # Subcommand options
    case "${prev}" in
        generate)
            opts="--patients --orders-per-patient --nurses-per-station --days --shift-config --output --timeout --verbose --dry-run"
            ;;
        validate)
            opts="--schedule --data --shift-config --max-tasks --output --verbose"
            ;;
        show-schedule)
            opts="--schedule --nurse --patient --day --shift --sort-by --output"
            ;;
        export-csv)
            opts="--schedule --data --output --no-header --verbose"
            ;;
        conflict-report)
            opts="--schedule --data --shift-config --output --verbose"
            ;;
        schedule-inspector)
            opts="--schedule --data --duration-threshold --shift-load-threshold --show-intervals --show-abnormal --output"
            ;;
        config-init)
            opts="--type --output -o"
            ;;
        completions)
            opts="--shell --output -o"
            ;;
        --type)
            opts="8h-shift 12h-shift"
            ;;
        --shell)
            opts="bash zsh"
            ;;
        --shift)
            opts="day evening night"
            ;;
        --sort-by)
            opts="time nurse patient day shift"
            ;;
        *)
            ;;
    esac

    # Add options that start with --
    if [[ "${cur}" == --* ]]; then
        local all_opts="${opts}"
        COMPREPLY=( $(compgen -W "${all_opts}" -- "${cur}") )
    else
        # Complete commands and positional args
        if [[ "${cur}" == -* ]] ; then
            COMPREPLY=( $(compgen -W "${opts}" -- "${cur}") )
        else
            COMPREPLY=( $(compgen -W "${opts}" -- "${cur}") )
        fi
    fi

    return 0
}

complete -F _nursing_schedule_completion nursing-schedule
complete -F _nursing_schedule_completion python -m cli.main
'''

ZSH_COMPLETION = '''#compdef nursing-schedule

_nursing_schedule() {
    local -a commands
    commands=(
        "generate:生成护理执行时间表"
        "validate:验证排班约束"
        "show-schedule:显示排班表"
        "export-csv:导出CSV格式"
        "conflict-report:生成冲突报告"
        "schedule-inspector:排班检查器"
        "config-init:生成配置文件模板"
        "completions:生成自动补全脚本"
    )

    local -a generate_opts
    generate_opts=(
        "--patients:生成的患者数量"
        "--orders-per-patient:每个患者的医嘱数量"
        "--nurses-per-station:每个病区的护士数量"
        "--days:排班天数"
        "--shift-config:班次配置文件路径"
        "--output:输出文件路径"
        "--timeout:求解器超时时间"
        "--verbose:详细输出模式"
        "--dry-run:干运行模式"
    )

    local -a validate_opts
    validate_opts=(
        "--schedule:排班文件路径"
        "--data:数据文件目录"
        "--shift-config:班次配置文件路径"
        "--max-tasks:每班次最大任务数"
        "--output:输出报告路径"
        "--verbose:详细输出模式"
    )

    local -a show_opts
    show_opts=(
        "--schedule:排班文件路径"
        "--nurse:按护士筛选"
        "--patient:按患者筛选"
        "--day:按天数筛选"
        "--shift:按班次类型筛选"
        "--sort-by:排序字段"
        "--output:输出到文件"
    )

    local -a config_init_opts
    config_init_opts=(
        "--type:配置类型(8h-shift或12h-shift)"
        "--output:输出文件路径"
        "-o:输出文件路径"
    )

    local -a completion_opts
    completion_opts=(
        "--shell:Shell类型(bash或zsh)"
        "--output:输出文件路径"
        "-o:输出文件路径"
    )

    if [[ ${CURRENT} -eq 2 ]]; then
        _describe 'command' commands
    else
        case ${words[2]} in
            generate)
                if [[ ${words[CURRENT-1]} == --* ]]; then
                    _describe 'option' generate_opts
                fi
                ;;
            validate)
                if [[ ${words[CURRENT-1]} == --* ]]; then
                    _describe 'option' validate_opts
                fi
                ;;
            show-schedule)
                if [[ ${words[CURRENT-1]} == --* ]]; then
                    _describe 'option' show_opts
                fi
                ;;
            config-init)
                if [[ ${words[CURRENT-1]} == --* ]]; then
                    _describe 'option' config_init_opts
                fi
                ;;
            completions)
                if [[ ${words[CURRENT-1]} == --* ]]; then
                    _describe 'option' completion_opts
                fi
                ;;
        esac
    fi
}

_nursing_schedule
'''


def generate_bash_completion() -> str:
    """Generate bash completion script.

    Returns:
        Bash completion script string
    """
    return BASH_COMPLETION


def generate_zsh_completion() -> str:
    """Generate zsh completion script.

    Returns:
        Zsh completion script string
    """
    return ZSH_COMPLETION


@click.command("completions")
@click.option(
    "--shell",
    "-s",
    "shell",
    type=click.Choice(["bash", "zsh"], case_sensitive=False),
    required=True,
    help="Shell type to generate completion for",
)
@click.option(
    "--output", "-o", "output_path", type=click.Path(), help="Output file path (default: stdout)"
)
def completions(shell: str, output_path: str = None):
    """Generate shell completion scripts.

    Generates a completion script for bash or zsh to enable tab completion
    for the nursing-schedule command.
    """
    if shell.lower() == "bash":
        content = generate_bash_completion()
    elif shell.lower() == "zsh":
        content = generate_zsh_completion()
    else:
        raise click.ClickException(f"Unsupported shell: {shell}")

    if output_path:
        output_dir = os.path.dirname(output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        click.echo(f"Completion script saved to: {output_path}")
        click.echo(f"Add to your shell profile:")
        if shell.lower() == "bash":
            click.echo(f"  source {output_path}")
        else:
            click.echo(f"  source {output_path}")
    else:
        click.echo(content)