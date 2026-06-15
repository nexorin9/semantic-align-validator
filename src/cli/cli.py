"""CLI entry point for semantic-align-validator."""
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from ..config.config import load_config
from ..extractor.extractor import extract
from ..comparator.comparator import compare
from ..grader.grader import grade
from ..reporter.json_report import save_json_report
from ..reporter.md_report import generate_markdown_report
from ..reporter.pdf_report import generate_pdf_report
from ..shared.types import (
    ValidationRun,
    Discrepancy,
    DiscrepancyType,
    ImpactLevel,
    TestItem,
)
from ..shared.audit import AuditOperation, get_logger

app = typer.Typer(
    name="semantic-align-validator",
    help="医技AI临床语义对齐验证框架",
)
console = Console()


def _build_discrepancies(
    unmatched_names: list[str],
    test_items: list[TestItem],
) -> list[Discrepancy]:
    """从未匹配项目名称列表构建 Discrepancy 对象。"""
    discrepancies = []
    for name in unmatched_names:
        # 基础影响级别：未知 → MEDIUM
        discrepancies.append(Discrepancy(
            item_name=name,
            affected_systems=[],  # 未匹配到任何系统
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.UNKNOWN,
            attribution="未在院内字典中找到匹配项",
            remediation="请确认该检验项目是否已纳入院内字典，或联系信息科补充映射",
            matched_codes={},
        ))
    return discrepancies


@app.command()
def validate(
    ai_report: Path = typer.Option(None, "--ai-report", help="AI产品报告文件 (JSON/TXT/PDF)"),
    dict_file: Path = typer.Option(None, "--dict", help="院内字典CSV文件"),
    output: Path = typer.Option(Path("./output"), "--output", "-o", help="报告输出目录"),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="YAML配置文件"),
    format: str = typer.Option("all", "--format", "-f", help="报告格式: json/md/pdf/all"),
) -> None:
    """主验证命令：解析AI报告 → 比对字典 → 生成差异报告."""
    if ai_report is None:
        console.print("[red]✗ 必须提供 --ai-report 参数[/red]")
        raise typer.Exit(code=1)
    if dict_file is None:
        console.print("[red]✗ 必须提供 --dict 参数[/red]")
        raise typer.Exit(code=2)
    cfg = load_config(str(config) if config else None)

    output.mkdir(parents=True, exist_ok=True)

    run_id = "cli-run"
    logger = get_logger(operator="cli")
    logger.log(
        AuditOperation.VALIDATION_START,
        run_id=run_id,
        ai_product_name=cfg.ai_product_name,
        ai_version=cfg.ai_version,
        dict_version=cfg.dict_version,
        detail=f"CLI验证开始: AI报告={ai_report}, 字典={dict_file}",
    )

    # Stage 1: Extract
    try:
        test_items = extract(
            str(ai_report),
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            operator="cli",
        )
        console.print(f"[green]✓[/green] 解析完成，提取到 {len(test_items)} 个检验项目")
    except FileNotFoundError:
        console.print(f"[red]✗ 文件不存在: {ai_report}[/red]")
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            detail=f"文件不存在: {ai_report}",
            status="FAIL",
        )
        raise typer.Exit(code=1)
    except Exception as e:
        console.print(f"[red]✗ 解析失败: {e}[/red]")
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            detail=f"解析失败: {e}",
            status="FAIL",
        )
        raise typer.Exit(code=1)

    item_names = [t.name for t in test_items]

    # Stage 2: Compare
    try:
        diff_matrix = compare(
            item_names,
            str(dict_file),
            cfg.similarity_threshold,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            operator="cli",
        )
        console.print(
            f"[green]✓[/green] 比对完成，"
            f"匹配 {len(diff_matrix.matched_items)} 项，"
            f"差异 {len(diff_matrix.unmatched_items)} 项"
        )
    except FileNotFoundError:
        console.print(f"[red]✗ 字典文件不存在: {dict_file}[/red]")
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            detail=f"字典文件不存在: {dict_file}",
            status="FAIL",
        )
        raise typer.Exit(code=2)
    except Exception as e:
        console.print(f"[red]✗ 字典错误: {e}[/red]")
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            detail=f"字典错误: {e}",
            status="FAIL",
        )
        raise typer.Exit(code=2)

    # Stage 3: Build Discrepancies + Grade
    discrepancies = _build_discrepancies(diff_matrix.unmatched_items, test_items)

    try:
        assessments = grade(
            test_items,
            discrepancies,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            operator="cli",
        )
        # 回填分级结果到 discrepancies
        assessment_map = {a["discrepancy"].item_name: a["impact"] for a in assessments}
        for d in discrepancies:
            if d.item_name in assessment_map:
                d.clinical_impact = assessment_map[d.item_name]

        console.print(
            f"[green]✓[/green] 影响分级完成，"
            f"高影响 {sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.HIGH)} 项，"
            f"中影响 {sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.MEDIUM)} 项，"
            f"低影响 {sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.LOW)} 项"
        )
    except Exception as e:
        console.print(f"[red]✗ 影响分级失败: {e}[/red]")
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            detail=f"影响分级失败: {e}",
            status="FAIL",
        )
        raise typer.Exit(code=1)

    # Build ValidationRun
    run = ValidationRun(
        run_id=run_id,
        ai_product_name=cfg.ai_product_name,
        ai_version=cfg.ai_version,
        dict_version=cfg.dict_version,
        status="completed",
        test_items=test_items,
        discrepancies=discrepancies,
    )

    # Stage 4: Report
    generated = []
    try:
        if format in ("json", "all"):
            json_path = output / "discrepancy_report.json"
            save_json_report(run, str(json_path))
            generated.append(str(json_path))
        if format in ("md", "all"):
            md_path = output / "discrepancy_report.md"
            generate_markdown_report(run, discrepancies, md_path)
            generated.append(str(md_path))
        if format in ("pdf", "all"):
            pdf_path = output / "discrepancy_report.pdf"
            generate_pdf_report(run, discrepancies, pdf_path)
            generated.append(str(pdf_path))
        logger.log(
            AuditOperation.VALIDATION_COMPLETE,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            detail=f"验证完成，差异项 {len(diff_matrix.unmatched_items)}，报告已生成",
        )
    except Exception as e:
        console.print(f"[red]✗ 报告生成失败: {e}[/red]")
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id=run_id,
            ai_product_name=cfg.ai_product_name,
            ai_version=cfg.ai_version,
            dict_version=cfg.dict_version,
            detail=f"报告生成失败: {e}",
            status="FAIL",
        )
        raise typer.Exit(code=1)

    # Summary table
    table = Table(title="验证摘要")
    table.add_column("指标", style="cyan")
    table.add_column("数值", style="green")
    table.add_row("提取项目数", str(len(test_items)))
    table.add_row("匹配项目数", str(len(diff_matrix.matched_items)))
    table.add_row("差异项目数", str(len(diff_matrix.unmatched_items)))
    table.add_row("高影响项", str(sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.HIGH)))
    table.add_row("中影响项", str(sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.MEDIUM)))
    table.add_row("低影响项", str(sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.LOW)))
    console.print(table)

    if generated:
        console.print("\n[bold green]报告已生成:[/bold green]")
        for p in generated:
            console.print(f"  {p}")

    if not diff_matrix.unmatched_items:
        console.print("[yellow]注意: 无差异项，但已生成报告[/yellow]")
        raise typer.Exit(code=3)

    console.print("[bold green]验证完成![/bold green]")


@app.command()
def report(
    run_id: str = typer.Option(..., "--run-id", help="验证记录ID"),
    format: str = typer.Option("all", "--format", "-f", help="报告格式: json/md/pdf/all"),
    output: Path = typer.Option(Path("./output"), "--output", "-o", help="报告输出目录"),
) -> None:
    """根据 run_id 生成特定格式报告（需要数据库支持）."""
    console.print(f"[yellow]report 命令需要数据库支持，当前 run_id={run_id}[/yellow]")
    console.print("[yellow]请使用 validate 命令进行完整验证流程[/yellow]")
    raise typer.Exit(code=1)


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", help="服务监听地址"),
    port: int = typer.Option(8000, "--port", help="服务监听端口"),
    reload: bool = typer.Option(False, "--reload", help="开发模式热重载"),
) -> None:
    """启动 API 服务."""
    import uvicorn
    from ..api.main import app as fastapi_app
    console.print(f"[bold cyan]启动 API 服务: http://{host}:{port}[/bold cyan]")
    uvicorn.run(fastapi_app, host=host, port=port, reload=reload)


if __name__ == "__main__":
    app()