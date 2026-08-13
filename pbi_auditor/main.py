"""PBI-Auditor — entrypoint CLI."""
from __future__ import annotations
import shutil
import time
import subprocess
from pathlib import Path
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from pbi_auditor.parser.metadata_parser import MetadataParser
from pbi_auditor.aggregator import Aggregator
from pbi_auditor.llm.executive_analyst import (
    generate_executive_analysis,
    _compute_maturity,
    _build_executive_summary,
    _is_approved,
)
from pbi_auditor.reporter.md_reporter import MdReporter
from pbi_auditor.reporter.json_reporter import JsonReporter

app = typer.Typer(help="Auditoria automatizada de projetos Power BI (.pbip)")
console = Console()

_STATUS_STYLE = {
    "ATENDE": "green",
    "NAO_ATENDE": "red bold",
    "AVISO": "yellow",
    "NA": "dim",
    "ERRO": "red",
}

_MODEL_FAST = "llama3.2:1b"
_MODEL_FULL = "qwen2.5-coder:7b"

_MAX_BLOCKERS_FULL_MODEL = 3
_MIN_SCORE_FULL_MODEL = 66

_CLONE_BASE_DIR = Path.home() / "_Projetos" / "AuditorClones"


def _is_gitlab_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


# Timeout do clone em segundos — evita travamento em repositórios grandes ou VPN lenta
_CLONE_TIMEOUT = 120


def _clone_repo(url: str) -> Path:
    _CLONE_BASE_DIR.mkdir(parents=True, exist_ok=True)

    repo_name = url.rstrip("/").split("/")[-1]
    if repo_name.endswith(".git"):
        repo_name = repo_name[:-4]

    clone_path = _CLONE_BASE_DIR / repo_name

    if clone_path.exists():
        console.print(f"[dim]Removendo clone anterior: {clone_path}[/dim]")
        shutil.rmtree(clone_path)

    console.print(f"[dim]Clonando repositório: {url}[/dim]")
    console.print(f"[dim]Destino: {clone_path}[/dim]")
    console.print(f"[dim]Timeout: {_CLONE_TIMEOUT}s — use --keep-clone para debug[/dim]")

    try:
        result = subprocess.run(
            ["git", "clone", "--depth=1", url, str(clone_path)],
            capture_output=True,
            text=True,
            timeout=_CLONE_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        console.print(
            f"[red]Timeout de {_CLONE_TIMEOUT}s atingido ao clonar {url}.[/red]\n"
            "Verifique a conectividade VPN ou use o caminho local do projeto."
        )
        if clone_path.exists():
            import stat
            def _force_remove_timeout(func, path, _):
                try:
                    Path(path).chmod(stat.S_IWRITE)
                    func(path)
                except Exception:
                    pass
            shutil.rmtree(clone_path, onerror=_force_remove_timeout)
        raise typer.Exit(code=1)

    if result.returncode != 0:
        console.print(f"[red]Erro ao clonar repositório:[/red]\n{result.stderr}")
        raise typer.Exit(code=1)

    console.print(f"[green]Clone concluído:[/green] {clone_path}")
    return clone_path


def _get_project_name(repo_path: Path) -> str:
    pbip_files = list(repo_path.glob("*.pbip"))
    if pbip_files:
        return pbip_files[0].stem
    return repo_path.name


def _select_model_auto(maturity: dict) -> tuple[str, str]:
    blockers = maturity.get("nao_atende_blocker", 0)
    score = maturity.get("score", 0)

    if blockers == 0:
        return "", "0 BLOCKERs — diagnóstico LLM desnecessário"

    if blockers <= _MAX_BLOCKERS_FULL_MODEL and score >= _MIN_SCORE_FULL_MODEL:
        return _MODEL_FULL, (
            f"{blockers} BLOCKER(s) + score {score}/100 — modelo completo ({_MODEL_FULL})"
        )

    return _MODEL_FAST, (
        f"{blockers} BLOCKER(s) + score {score}/100 — modelo rápido ({_MODEL_FAST})"
    )


@app.command()
def audit(
    repo_path: str = typer.Argument(
        ...,
        help="Caminho local do repositório .pbip OU URL GitLab para clone automático.",
    ),
    output_dir: Path = typer.Option(Path("output"), help="Diretório de saída"),
    ollama_url: str = typer.Option("http://localhost:11434", help="URL do Ollama"),
    model: str = typer.Option(
        "",
        help="Modelo Ollama explícito. Sobrescreve a seleção automática.",
    ),
    fast: bool = typer.Option(
        False,
        help=f"Força modo rápido com {_MODEL_FAST}, independente do score.",
    ),
    skip_ai: bool = typer.Option(
        False,
        help="Pula diagnósticos LLM. Score e resumo sempre gerados.",
    ),
    keep_clone: bool = typer.Option(
        False,
        help="Mantém o clone local após a auditoria (útil para debug).",
    ),
    check_data: bool = typer.Option(
        False,
        help="Valida integridade referencial via SQL Server (requer conectividade ao CorporateSqlServer).",
    ),
):
    """
    Executa a auditoria completa de um projeto .pbip.

    Aceita caminho local ou URL GitLab:\n
      pbi-auditor C:\\caminho\\do\\projeto\n
      pbi-auditor https://gitlab.empresa.com.br/grupo/projeto.git\n
    \n
    Modos de operação:\n
      (padrão)          Seleção automática de modelo por score e BLOCKERs.\n
      --fast            Força llama3.2:1b independente do score.\n
      --skip-ai         Sem LLM. Score e resumo determinísticos. ~1-2s.\n
      --model <nome>    Sobrescreve a seleção automática.\n
      --keep-clone      Mantém o clone local após a auditoria.\n
      --check-data      Valida missing keys via SQL Server (requer rede corporativa).\n
    \n
    Seleção automática:\n
      0 BLOCKERs                          → sem LLM\n
      1-3 BLOCKERs + score >= 66          → qwen2.5-coder:7b\n
      4+ BLOCKERs ou score < 66           → llama3.2:1b\n
    """
    start = time.time()
    cloned = False
    effective_path: Path

    # ── Detecção de URL vs caminho local ─────────────────────────────────────
    if _is_gitlab_url(repo_path):
        effective_path = _clone_repo(repo_path)
        cloned = True
    else:
        effective_path = Path(repo_path)
        if not effective_path.exists():
            console.print(f"[red]Caminho não encontrado: {effective_path}[/red]")
            raise typer.Exit(code=1)

    project_name = _get_project_name(effective_path)

    console.print(Panel(
        f"[bold cyan]PBI-Auditor[/bold cyan]\n"
        f"[yellow]Projeto:[/yellow] {project_name}\n"
        f"[yellow]Caminho:[/yellow] {effective_path}",
        title="Auditoria de Deploy",
        border_style="cyan",
    ))

    console.print("[dim]Extraindo metadados...[/dim]")
    parser = MetadataParser(effective_path)
    metadata = parser.extract()

    console.print("[dim]Executando validadores...[/dim]")
    if check_data:
        console.print("[dim]Modo --check-data ativo — validando integridade referencial via SQL Server...[/dim]")

    aggregator = Aggregator(metadata, ollama_url=ollama_url, check_data=check_data)
    results = aggregator.run_all()

    # Score e resumo — sempre determinísticos
    maturity = _compute_maturity(results)
    executive_summary = _build_executive_summary(
        project_name, results, maturity, _is_approved(results)
    )
    analysis: dict = {
        "maturity": maturity,
        "executive_summary": executive_summary,
        "root_causes": [],
        "approved": _is_approved(results),
    }

    # Seleção de modelo
    if skip_ai:
        effective_model = ""
        model_reason = "modo --skip-ai — diagnósticos LLM desabilitados"
        use_llm = False
    elif model:
        effective_model = model
        model_reason = f"modelo explícito via --model ({model})"
        use_llm = True
    elif fast:
        effective_model = _MODEL_FAST
        model_reason = f"modo --fast ({_MODEL_FAST})"
        use_llm = True
    else:
        effective_model, model_reason = _select_model_auto(maturity)
        use_llm = bool(effective_model)

    console.print(f"[dim]Modelo LLM: {model_reason}[/dim]")

    if use_llm:
        console.print(
            f"[dim]Gerando diagnósticos com IA ({effective_model})...[/dim]"
        )
        analysis = generate_executive_analysis(
            results, project_name, ollama_url, model=effective_model
        )

    # Injeta dados de uso detalhados no analysis para o reporter
    analysis["usage_detail"] = metadata.get("_usage_detail", {})
    analysis["llm_model"] = effective_model or "nenhum"
    analysis["llm_model_reason"] = model_reason

    console.print(
        f"[dim]Score de maturidade: "
        f"[bold]{maturity.get('score', '—')}/100[/bold] — "
        f"{maturity.get('classification', '—')}[/dim]"
    )

    elapsed = time.time() - start

    table = Table(
        title=f"Resultados da Auditoria — {project_name}",
        show_lines=True,
    )
    table.add_column("ID", style="bold", width=6)
    table.add_column("Status", width=14)
    table.add_column("Evidência")

    for r in results:
        style = _STATUS_STYLE.get(r.status, "")
        table.add_row(r.rule_id, r.status, r.evidence or "", style=style)

    console.print(table)

    # Relatórios
    reporter = MdReporter(
        results, project_name=project_name, elapsed=elapsed, analysis=analysis
    )
    md_path = reporter.write(output_dir)

    safe_name = project_name.replace("/", "-").replace("\\", "-")
    json_path = output_dir / f"sentinel_report — {safe_name}.json"
    exit_code = JsonReporter(
        results, project_name=project_name, elapsed=elapsed, analysis=analysis
    ).write(json_path)

    # Cópia no diretório do projeto (apenas para projetos locais)
    if not cloned:
        project_parecer = effective_path / md_path.name
        try:
            shutil.copy2(md_path, project_parecer)
            console.print(f"[dim]Parecer copiado para: {project_parecer}[/dim]")
        except Exception as exc:
            console.print(
                f"[yellow]Aviso: não foi possível copiar o parecer: {exc}[/yellow]"
            )

    # ── Limpeza do clone ──────────────────────────────────────────────────────
    if cloned and not keep_clone:
        try:
            import stat

            def _force_remove(func, path, _exc_info):
                try:
                    Path(path).chmod(stat.S_IWRITE)
                    func(path)
                except Exception:
                    pass

            shutil.rmtree(effective_path, onerror=_force_remove)
            console.print(f"[dim]Clone removido: {effective_path}[/dim]")
        except Exception as exc:
            console.print(
                f"[yellow]Aviso: não foi possível remover o clone: {exc}[/yellow]"
            )
    elif cloned and keep_clone:
        console.print(f"[dim]Clone mantido (--keep-clone): {effective_path}[/dim]")

    verdict = "[green]✅ APROVADO[/green]" if exit_code == 0 else "[red]❌ REPROVADO[/red]"
    summary_preview = (analysis.get("executive_summary", "") or "")[:120]

    console.print(Panel(
        f"Resultado: {verdict}\n"
        f"[bold]Score de maturidade: {maturity.get('score', '—')}/100 — "
        f"{maturity.get('classification', '—')}[/bold]\n"
        f"[dim]{summary_preview}...[/dim]\n\n"
        f"[dim]Modelo LLM: {model_reason}[/dim]\n"
        f"[dim]Tempo de análise: {elapsed:.1f}s[/dim]\n"
        f"[dim]Relatórios: {output_dir}/[/dim]",
        title=project_name,
        border_style="green" if exit_code == 0 else "red",
    ))

    raise SystemExit(exit_code)


if __name__ == "__main__":
    app()