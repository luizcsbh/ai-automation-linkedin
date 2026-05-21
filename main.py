"""
AI Automation LinkedIn — Entry Point Principal

Comandos:
    python main.py                    → modo interativo
    python main.py "Desenvolvedor Python"  → busca direta

Fluxo Completo:
    START_AUTOMATION → busca → loop vagas → ATS → currículo → candidatura → log
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.text import Text

# Garante que o projeto raiz está no path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import (
    LINKEDIN_EMAIL,
    LINKEDIN_PASSWORD,
    BASE_RESUME_PATH,
    ATS_THRESHOLD,
    LOG_FILE,
)
from src.automation.linkedin_bot import LinkedInBot
from src.utils.logger import log_info, log_error

console = Console()


def _print_banner() -> None:
    """Exibe banner de boas-vindas."""
    banner = Text()
    banner.append("🤖  AI AUTOMATION LINKEDIN\n", style="bold cyan")
    banner.append("Sistema Inteligente de Candidaturas Automáticas\n", style="dim white")
    banner.append("─" * 45 + "\n", style="dim")
    banner.append(f"📧 Email:       {LINKEDIN_EMAIL or '⚠️  não configurado'}\n", style="white")
    banner.append(f"📄 Currículo:   {BASE_RESUME_PATH}\n", style="white")
    banner.append(f"📊 ATS Mínimo:  {ATS_THRESHOLD}%\n", style="white")
    banner.append(f"📋 Log:         {LOG_FILE}\n", style="white")

    console.print(Panel(banner, title="[bold green]v1.0.0[/bold green]", border_style="cyan"))


def _validate_config() -> bool:
    """Valida configurações obrigatórias antes de iniciar."""
    errors = []

    if not LINKEDIN_EMAIL:
        errors.append("❌ LINKEDIN_EMAIL não configurado no .env")
    if not LINKEDIN_PASSWORD:
        errors.append("❌ LINKEDIN_PASSWORD não configurado no .env")
    if not Path(BASE_RESUME_PATH).exists():
        errors.append(
            f"❌ Currículo base não encontrado: {BASE_RESUME_PATH}\n"
            "   → Copie seu PDF para: curriculos/curriculo_base.pdf"
        )

    if errors:
        console.print("\n[bold red]Configuração incompleta:[/bold red]")
        for err in errors:
            console.print(f"  {err}", style="red")
        console.print(
            "\n[yellow]Solução:[/yellow] Copie .env.example → .env e preencha os dados.\n"
        )
        return False

    return True


async def run_automation(query: str) -> None:
    """Executa o sistema completo de automação."""
    bot = LinkedInBot()
    await bot.START_AUTOMATION(query)


def main() -> None:
    """Entry point principal."""
    _print_banner()

    if not _validate_config():
        sys.exit(1)

    # Obtém query via argumento CLI ou prompt interativo
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        console.print(f"\n🎯 Busca via argumento: [bold cyan]{query}[/bold cyan]\n")
    else:
        console.print()
        query = Prompt.ask(
            "[bold cyan]Digite a vaga[/bold cyan]",
            default="Desenvolvedor Python",
        )

    if not query.strip():
        console.print("[red]Nenhuma vaga informada. Encerrando.[/red]")
        sys.exit(1)

    console.print(f"\n[bold green]🚀 Iniciando automação para:[/bold green] [cyan]{query}[/cyan]\n")

    try:
        asyncio.run(run_automation(query))
    except KeyboardInterrupt:
        console.print("\n\n[yellow]⚠️  Automação interrompida pelo usuário[/yellow]")
    except Exception as e:
        log_error("Erro fatal", e)
        console.print(f"\n[bold red]Erro fatal:[/bold red] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
