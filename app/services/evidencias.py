"""Objetos privados no MinIO. Leituras antigas e execução local podem usar o banco/disco."""
import base64
import binascii
import os
from functools import lru_cache
from pathlib import Path
from io import BytesIO

from app.core.config import BASE_DIR, MINIO_BUCKET, MINIO_ENDPOINT


@lru_cache
def cliente():
    from minio import Minio
    from urllib3 import PoolManager, Timeout

    s3 = Minio(
        MINIO_ENDPOINT,
        access_key=os.environ["MINIO_ACCESS_KEY"],
        secret_key=os.environ["MINIO_SECRET_KEY"],
        secure=os.getenv("MINIO_SECURE", "false").lower() == "true",
        http_client=PoolManager(timeout=Timeout(connect=2, read=4), retries=False),
    )
    if not s3.bucket_exists(MINIO_BUCKET):
        from minio.error import S3Error

        try:
            s3.make_bucket(MINIO_BUCKET)
        except S3Error as error:
            if error.code != "BucketAlreadyOwnedByYou":
                raise
    return s3


@lru_cache
def cifra():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    valor = os.getenv("EVIDENCE_ENCRYPTION_KEY")
    if not valor:
        return None
    try:
        chave = base64.urlsafe_b64decode(valor)
        if len(chave) != 32:
            raise ValueError
    except (ValueError, binascii.Error) as error:
        raise ValueError("EVIDENCE_ENCRYPTION_KEY deve conter 32 bytes em Base64URL") from error
    return AESGCM(chave)


def guardar(chave: str, conteudo: bytes) -> str:
    aes = cifra()
    if aes:
        nonce = os.urandom(12)
        conteudo = b"ALPR1" + nonce + aes.encrypt(nonce, conteudo, chave.encode())
    cliente().put_object(MINIO_BUCKET, chave, BytesIO(conteudo), len(conteudo))
    return chave


def arquivo_local(chave: str) -> Path:
    return BASE_DIR / "logs" / "recortes" / Path(chave).name


def ler(chave: str) -> bytes | None:
    if chave.startswith("local/"):
        try:
            return arquivo_local(chave).read_bytes()
        except FileNotFoundError:
            return None
    from minio.error import S3Error

    try:
        resposta = cliente().get_object(MINIO_BUCKET, chave)
    except S3Error as error:
        if error.code == "NoSuchKey":
            return None
        raise
    try:
        conteudo = resposta.read()
    finally:
        resposta.close()
        resposta.release_conn()
    if conteudo.startswith(b"ALPR1"):
        aes = cifra()
        if aes is None:
            raise RuntimeError("Configure a chave para ler a evidência criptografada")
        return aes.decrypt(conteudo[5:17], conteudo[17:], chave.encode())
    return conteudo


def remover(chave: str) -> None:
    if chave.startswith("local/"):
        arquivo_local(chave).unlink(missing_ok=True)
        return
    cliente().remove_object(MINIO_BUCKET, chave)


def imagem_da_leitura(leitura) -> bytes | None:
    return ler(leitura.imagem_objeto) if leitura.imagem_objeto else leitura.imagem


def tem_imagem(leitura) -> bool:
    return bool(leitura.imagem_objeto or leitura.imagem is not None)
