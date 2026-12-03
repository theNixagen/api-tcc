"""Mede o reconhecimento e as operações HTTP da instalação de testes."""

import argparse
import csv
import logging
import math
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import requests


def p95(tempos):
    return sorted(tempos)[math.ceil(len(tempos) * 0.95) - 1]


def avaliar_ocr(args):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.services.alpr_service import inferir_imagem
    from app.services.validacao_leitura import avaliar_leitura, normalizar_texto_ocr

    # A avaliação usa o mesmo fluxo de inferência e guarda apenas os agregados.
    grupos = defaultdict(list)
    with args.rotulos.open(encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        if not {"arquivo", "placa", "condicao"}.issubset(leitor.fieldnames or []):
            raise ValueError("O CSV deve ter as colunas arquivo, placa, condicao")
        for numero, linha in enumerate(leitor, start=1):
            caminho = args.rotulos.parent / linha["arquivo"]
            esperado = normalizar_texto_ocr(linha["placa"])
            inicio = perf_counter()
            deteccoes = inferir_imagem(-numero, caminho.name, caminho.read_bytes(), registrar_recortes=False)
            segundos = perf_counter() - inicio
            candidatos = {d["placa"] for d in deteccoes if d["placa"]}
            aceitos = {
                d["placa"] for d in deteccoes if avaliar_leitura(
                    d["placa"], d["confianca_deteccao"], d["confianca_ocr"],
                )[0] == "aceita"
            }
            referencia = {esperado} if esperado else set()
            amostra = (candidatos == referencia, aceitos == referencia, segundos)
            grupos["Total"].append(amostra)
            grupos[linha["condicao"] or "Sem condição informada"].append(amostra)
    if not grupos:
        raise ValueError("Forneça ao menos uma imagem rotulada")
    total = 0
    print("Condição | Amostras | OCR exato | Aceitação exata | Média (s) | p95 (s)")
    for nome, amostras in grupos.items():
        ocr, aceitas, tempos = zip(*amostras)
        total_grupo = sum(ocr) / len(amostras)
        print(f"{nome} | {len(amostras)} | {total_grupo:.1%} | {sum(aceitas) / len(amostras):.1%} | {sum(tempos) / len(tempos):.3f} | {p95(tempos):.3f}")
        if nome == "Total":
            total = total_grupo
    print(f"Meta de acurácia exata: {args.meta:.0%}")
    return total >= args.meta


def avaliar_api(args):
    import os
    from uuid import uuid4

    def medir(indice):
        url = args.url.rstrip("/")
        token = os.getenv("ALPR_TEST_TOKEN", "")
        secret = os.getenv("ALPR_TEST_CAMERA_SECRET", "")
        inicio = perf_counter()
        try:
            if args.imagem:
                with args.imagem.open("rb") as imagem:
                    resposta = requests.post(
                        f"{url}/alpr", headers={"X-Camera-Secret": secret},
                        files={"imagem": (args.imagem.name, imagem)}, timeout=10,
                        data={"captura_id": str(uuid4())},
                    )
                sucesso = resposta.status_code == 202
            else:
                resposta = requests.get(f"{url}{args.rota}", headers={"Authorization": f"Bearer {token}"}, timeout=10)
                sucesso = resposta.status_code == 200
        except requests.RequestException:
            sucesso = False
        return sucesso, perf_counter() - inicio

    with ThreadPoolExecutor(max_workers=args.concorrencia) as executor:
        acertos, tempos = zip(*executor.map(medir, range(args.amostras)))
    print(f"Respostas esperadas: {sum(acertos)}/{args.amostras} · p95: {p95(tempos):.3f} s · maior: {max(tempos):.3f} s")
    return all(acertos) and max(tempos) <= 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    ocr = comandos.add_parser("ocr")
    ocr.add_argument("rotulos", type=Path)
    ocr.add_argument("--meta", type=float, default=0.90)
    api = comandos.add_parser("api")
    api.add_argument("url")
    api.add_argument("--rota", default="/health/ready")
    api.add_argument("--imagem", type=Path, help="Envia imagens e cria leituras no ambiente de teste")
    api.add_argument("--amostras", type=int, default=30)
    api.add_argument("--concorrencia", type=int, default=1)
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)
    if args.comando == "ocr":
        if not 0 < args.meta <= 1:
            parser.error("--meta deve estar entre 0 e 1")
        return avaliar_ocr(args)
    if args.amostras < 1 or args.concorrencia < 1:
        parser.error("Amostras e concorrência devem ser positivas")
    return avaliar_api(args)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
