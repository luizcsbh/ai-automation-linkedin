"""
Sistema de Logs Estruturado para AI Automation LinkedIn.

Formato do log:
[DATA]
Vaga:
Empresa:
ATS Score:
Curriculo:
Metodo: (Selecionado | Upload)
Status:
"""
import sys
from datetime import datetime
from pathlib import Path
from loguru import logger

from config.settings import LOG_FILE


def setup_logger() -> None:
    """Configura o logger com saída para arquivo e console."""
    logger.remove()

    # Console com formatação rich
    logger.add(
        sys.stdout,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{message}</cyan>",
        level="INFO",
        colorize=True,
    )

    # Arquivo estruturado
    logger.add(
        str(LOG_FILE),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
        level="DEBUG",
        rotation="10 MB",
        retention="30 days",
        encoding="utf-8",
    )


def log_application(
    vaga: str,
    empresa: str,
    ats_score: float,
    curriculo: str,
    metodo: str,
    status: str,
) -> None:
    """ Registra candidatura em formato de bloco para o dashboard. """
    data = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = (
        f"\n[{data}]\n"
        f"Vaga: {vaga}\n"
        f"Empresa: {empresa}\n"
        f"ATS Score: {ats_score:.1f}%\n"
        f"Curriculo: {curriculo}\n"
        f"Metodo: {metodo}\n"
        f"Status: {status}\n"
    )
    logger.info(entry)


def log_error(message: str, exc: Exception | None = None) -> None:
    """Registra erro no log."""
    if exc:
        logger.error(f"{message} | Erro: {exc}")
    else:
        logger.error(message)


def log_warning(message: str) -> None:
    """Registra aviso no log."""
    logger.warning(message)


def log_info(message: str) -> None:
    """Registra informação no log."""
    logger.info(message)


# Inicializa automaticamente ao importar
setup_logger()
