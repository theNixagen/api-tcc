"""Fila de envio persistente do dispositivo de captura."""

import json
import logging
from datetime import datetime
from threading import Event, Thread
from time import monotonic

import requests

logger = logging.getLogger(__name__)


def salvar_json(caminho, dados):
    temporario = caminho.with_suffix(".json.tmp")
    temporario.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
    temporario.replace(caminho)


class Sincronizador:
    def __init__(self, pasta, enviar, api_url, secret, retencao_dias):
        self.pasta = pasta
        self.enviar = enviar
        self.URL = f"{api_url.rstrip('/')}/alpr/camera/estado"
        self.headers = {"X-Camera-Secret": secret}
        self.retencao_dias = retencao_dias
        self.encerrar = Event()
        self.acordar = Event()
        self.erro = None
        self.thread = Thread(target=self._executar, name="envio-capturas", daemon=True)
        self.thread.start()

    def submit(self, *_):
        # O JSON no disco é a fila. O sinal só antecipa a próxima consulta.
        self.acordar.set()

    def informar_falha(self, mensagem):
        self.erro = mensagem
        self.acordar.set()

    def shutdown(self, wait=True):
        self.encerrar.set()
        self.acordar.set()
        if wait:
            self.thread.join()

    def _estado(self):
        try:
            resposta = requests.post(self.URL, headers=self.headers, json={"erro": self.erro}, timeout=(2, 3), allow_redirects=False)
            if resposta.status_code != 204:
                logger.warning("Falha ao informar estado da câmera: HTTP %s", resposta.status_code)
        except requests.RequestException:
            logger.warning("Falha de rede ao informar estado da câmera")

    def _executar(self):
        ultima_tentativa = {}
        proximo_estado = proximo_envio = 0
        encontrou = False
        erro_informado = None
        while not self.encerrar.is_set():
            agora = monotonic()
            if agora >= proximo_estado or self.erro != erro_informado:
                erro_informado = self.erro
                self._estado()
                proximo_estado = monotonic() + 20
            if agora >= proximo_envio:
                encontrou = self._sincronizar(ultima_tentativa)
                proximo_envio = monotonic() + (0 if encontrou else 2)
            self.acordar.wait(0.1 if encontrou else 1)
            self.acordar.clear()
        if self.erro is not None and erro_informado != self.erro:
            self._estado()

    def _sincronizar(self, ultima_tentativa):
        for relatorio in sorted(self.pasta.glob("*.json")):
            if self.encerrar.is_set():
                return False
            if monotonic() < ultima_tentativa.get(relatorio, 0):
                continue
            try:
                dados = json.loads(relatorio.read_text(encoding="utf-8"))
                status = dados.get("envio", {}).get("status")
                imagem = relatorio.with_suffix(".jpg")
                if status == "aceita":
                    self._limpar_enviada(relatorio, imagem, dados)
                elif dados.get("captura_id") and imagem.is_file():
                    if self.enviar(imagem, relatorio, dados):
                        ultima_tentativa.pop(relatorio, None)
                    else:
                        ultima_tentativa[relatorio] = monotonic() + 20
                    return True
            except (OSError, ValueError, AttributeError):
                logger.exception("Falha ao ler captura local %s", relatorio.name)
                ultima_tentativa[relatorio] = monotonic() + 60
        return False

    def _limpar_enviada(self, relatorio, imagem, dados):
        if self.retencao_dias <= 0:
            return
        idade = datetime.now().timestamp() - relatorio.stat().st_mtime
        if idade < self.retencao_dias * 86400:
            return
        imagem.unlink(missing_ok=True)
        imagem.with_stem(f"{imagem.stem}_recorte").unlink(missing_ok=True)
        relatorio.unlink()
