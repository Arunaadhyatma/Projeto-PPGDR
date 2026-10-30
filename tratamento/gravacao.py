"""Substituição atômica por arquivo e reversão de falhas durante um lote.

Não é uma transação de banco de dados: encerramento forçado do processo ou
queda de energia entre arquivos ainda exige conferência/reconciliação.
"""

from contextlib import contextmanager
from contextvars import ContextVar
import os
from pathlib import Path
import tempfile


_transacao = ContextVar("gravacao_lattes", default=None)


@contextmanager
def bloquear_coleta(pasta=Path("dados"), *, nome=".gravacao_lattes.lock"):
    """Impede dois salvamentos simultâneos; o sistema libera ao sair do processo."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    if not isinstance(nome, str) or not nome or Path(nome).name != nome or nome in (".", ".."):
        raise ValueError("Nome do bloqueio inválido.")
    caminho = pasta / nome
    if caminho.is_symlink():
        raise ValueError("Arquivo de bloqueio inválido.")
    with caminho.open("a+b") as arquivo:
        if arquivo.tell() == 0:
            arquivo.write(b"0")
            arquivo.flush()
        arquivo.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise RuntimeError("Há outro salvamento em andamento. Aguarde sua conclusão.") from None
        try:
            yield
        finally:
            arquivo.seek(0)
            if os.name == "nt":
                msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(arquivo.fileno(), fcntl.LOCK_UN)


def _substituir(caminho, conteudo):
    caminho = Path(caminho)
    if caminho.is_symlink():
        raise ValueError("Destino de gravação não pode ser link simbólico.")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(dir=caminho.parent, prefix=".lattes_", suffix=".tmp", delete=False) as arquivo:
            temporario = Path(arquivo.name)
            arquivo.write(conteudo)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)


def escrever_atomico(caminho, conteudo):
    caminho = Path(caminho).absolute()
    estado = _transacao.get()
    if estado is not None:
        if caminho not in estado:
            estado[caminho] = [caminho.read_bytes() if caminho.exists() else None, None, None]
        anterior, gravado, _ = estado[caminho]
        esperado = anterior if gravado is None else gravado
        atual = caminho.read_bytes() if caminho.exists() else None
        if atual != esperado:
            raise RuntimeError("Um arquivo de dados mudou durante a gravação.")
        # Registra a intenção antes de os.replace: uma interrupção pode ocorrer
        # depois da substituição e antes da confirmação na linha seguinte.
        estado[caminho][2] = conteudo
    _substituir(caminho, conteudo)
    if estado is not None:
        estado[caminho][1] = conteudo
        estado[caminho][2] = None


@contextmanager
def transacao_gravacao():
    """Reverte arquivos efetivamente escritos se uma operação do lote falhar."""
    if _transacao.get() is not None:
        yield
        return
    estado = {}
    token = _transacao.set(estado)
    try:
        yield
    except BaseException as erro:
        falhas = []
        for caminho, (original, gravado, tentativa) in reversed(list(estado.items())):
            if gravado is None and tentativa is None:
                continue
            try:
                if caminho.is_symlink():
                    raise RuntimeError("Arquivo alterado por outra operação.")
                atual = caminho.read_bytes() if caminho.exists() else None
                if atual == original:
                    continue  # A tentativa não chegou a substituir o arquivo.
                if atual is None or atual not in (gravado, tentativa):
                    raise RuntimeError("Arquivo alterado por outra operação.")
                if original is None:
                    caminho.unlink()
                else:
                    _substituir(caminho, original)
            except Exception:
                falhas.append(caminho.name)
        if falhas:
            raise RuntimeError("Reversão incompleta. Confira os arquivos antes de repetir: "
                               + ", ".join(falhas)) from erro
        raise
    finally:
        _transacao.reset(token)
