"""Análise do lote em paralelo, sem interface.

Lê vários arquivos ao mesmo tempo (um pool de threads), avisa cada resultado por um callback e obedece ao
cancelamento: depois de cancelar, nenhum arquivo novo é iniciado e as leituras em andamento são interrompidas na hora
(o Tesseract é encerrado; esses arquivos continuam pendentes). Cada arquivo tem um tempo de leitura (budget): passou
dele, volta como não identificado em vez de prender a análise por minutos.
"""

import logging
import threading
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from rdf.core.config import PARALLEL_WORKERS
from rdf.core.ocr import READ_BUDGET_SECONDS, AnalysisCancelled, analyze_document, reading_guard

LOGGER = logging.getLogger('rdf')


def _guarded(analyze, path, page, cancel_event, budget):
    """Uma leitura com a guarda desta thread: o cancelamento e o tempo valem para cada Tesseract dela."""
    with reading_guard(cancel_event.is_set, budget):
        return analyze(path, page)


def run_analysis(
    files, pages, build_row, emit, cancel_event, discard_event=None, analyze=None, workers=None, budget=None
):
    """Analisa os arquivos e chama emit(tipo, dado) a cada novidade; devolve quantos terminaram.

    tipos: 'result' (linha pronta), 'error' ((caminho, exceção)), 'progress' ((feitos, total, caminho)),
    'fatal' (exceção) e, sempre por último, 'finished'. build_row(caminho, resultado) monta a linha.
    Com discard_event ligado, resultados e erros não são enviados (a tela vai descartá-los). budget: segundos de
    leitura por arquivo (padrão READ_BUDGET_SECONDS)."""
    budget = READ_BUDGET_SECONDS if budget is None else budget
    analyze = analyze or analyze_document
    discard_event = discard_event or threading.Event()
    total = len(files)
    pool_size = min(workers or PARALLEL_WORKERS, max(1, total))
    iterator = iter(files)
    running = {}
    completed = 0

    def submit_next(pool):
        if cancel_event.is_set():
            return False
        try:
            path = next(iterator)
        except StopIteration:
            return False
        running[pool.submit(_guarded, analyze, path, pages.get(path, 0), cancel_event, budget)] = path
        return True

    try:
        with ThreadPoolExecutor(max_workers=pool_size, thread_name_prefix='ocr') as pool:
            for _ in range(pool_size):
                submit_next(pool)
            while running:
                done, _pending = wait(tuple(running), return_when=FIRST_COMPLETED)
                for future in done:
                    path = running.pop(future)
                    try:
                        row, failure = build_row(path, future.result()), None
                    except AnalysisCancelled:
                        continue  # interrompido pelo cancelamento: o arquivo fica pendente, sem erro
                    except Exception as exc:
                        row, failure = None, exc
                    completed += 1
                    if failure is not None:
                        LOGGER.error('Falha ao analisar %s', path, exc_info=failure)
                        if not discard_event.is_set():
                            emit('error', (path, failure))
                    elif not discard_event.is_set():
                        emit('result', row)
                    emit('progress', (completed, total, path))
                    submit_next(pool)
    except Exception as exc:
        LOGGER.exception('Falha geral na análise')
        emit('fatal', exc)
    finally:
        emit('finished', None)
    return completed
