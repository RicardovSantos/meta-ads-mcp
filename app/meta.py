"""Cliente da Graph/Marketing API da Meta.

Autenticação: token de usuário do sistema (não expira) + appsecret_proof (HMAC do token com a
chave secreta do app) em toda chamada. Versão da API configurável por META_API_VERSION.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any

import httpx

log = logging.getLogger("meta-ads-mcp")

BASE = "https://graph.facebook.com"

# códigos de erro da Meta que significam "calma, limite de chamadas"
CODIGOS_LIMITE = {4, 17, 32, 613, 80000, 80001, 80002, 80003, 80004, 80005, 80006, 80008, 80014}


class ErroMeta(Exception):
    """Mensagem já segura para mostrar (sem token)."""


def act(conta: str) -> str:
    """Normaliza o id da conta de anúncios para 'act_123'."""
    c = (conta or "").strip()
    if c.startswith("act_"):
        c = c[4:]
    if not c.isdigit():
        raise ErroMeta(f"Conta de anúncios inválida: '{conta}'. Use o número (ex.: 1234567890) ou act_1234567890.")
    return f"act_{c}"


def so_id(valor: str, campo: str = "id") -> str:
    v = (valor or "").strip()
    if not v.isdigit():
        raise ErroMeta(f"{campo} inválido: '{valor}'. Deve ser só números.")
    return v


class Meta:
    def __init__(self, token: str, app_secret: str, versao: str = "v26.0", base: str = BASE):
        self._token, self._segredo = token, app_secret
        self.versao = versao if versao.startswith("v") else f"v{versao}"
        self._http = httpx.AsyncClient(base_url=f"{base}/{self.versao}", timeout=60.0,
                                       headers={"Accept": "application/json"})

    async def fechar(self) -> None:
        await self._http.aclose()

    def _prova(self) -> str:
        return hmac.new(self._segredo.encode(), self._token.encode(), hashlib.sha256).hexdigest()

    async def chamar(self, metodo: str, caminho: str, params: dict | None = None, corpo: dict | None = None) -> Any:
        params = {k: self._valor(v) for k, v in (params or {}).items() if v not in (None, "")}
        dados_form = {k: self._valor(v) for k, v in (corpo or {}).items() if v is not None}
        auth = {"access_token": self._token}
        if self._segredo:
            auth["appsecret_proof"] = self._prova()
        r = await self._http.request(metodo, "/" + caminho.lstrip("/"), params={**params, **auth} if metodo == "GET" or metodo == "DELETE"
                                     else {**auth}, data=dados_form if metodo == "POST" else None)
        try:
            dados = r.json() if r.content else None
        except ValueError:
            dados = r.text
        if r.status_code >= 400 or (isinstance(dados, dict) and "error" in dados):
            raise ErroMeta(self._explicar(r.status_code, dados, metodo, caminho))
        return dados

    @staticmethod
    def _valor(v: Any) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (dict, list)):
            import json
            return json.dumps(v, ensure_ascii=False)
        return str(v)

    @staticmethod
    def _explicar(status: int, dados: Any, metodo: str, caminho: str) -> str:
        e = (dados or {}).get("error", {}) if isinstance(dados, dict) else {}
        codigo, sub = e.get("code"), e.get("error_subcode")
        msg = e.get("error_user_msg") or e.get("message") or ""
        dica = ""
        if codigo in CODIGOS_LIMITE:
            dica = " Limite de chamadas da Meta atingido: espere alguns minutos e tente de novo."
        elif codigo == 190:
            dica = (" O token expirou ou foi revogado. Gere um novo token do usuário do sistema "
                    "(Configurações do negócio > Usuários do sistema) e atualize META_ACCESS_TOKEN.")
        elif codigo in (10, 200, 299) or status == 403:
            dica = (" Falta permissão: confira se o usuário do sistema tem esta conta/página atribuída com controle "
                    "total e se o token foi gerado com ads_management, ads_read e business_management.")
        elif codigo == 100:
            dica = " Parâmetro inválido ou campo que não existe nesta versão da API."
        log.info("erro meta %s em %s %s (code=%s sub=%s)", status, metodo, caminho, codigo, sub)
        return f"A Meta respondeu {status} em {metodo} {caminho}. {str(msg)[:500]}{dica}".strip()

    async def get(self, caminho: str, params: dict | None = None) -> Any:
        return await self.chamar("GET", caminho, params)

    async def post(self, caminho: str, corpo: dict) -> Any:
        return await self.chamar("POST", caminho, corpo=corpo)

    async def delete(self, caminho: str) -> Any:
        return await self.chamar("DELETE", caminho)

    async def todos(self, caminho: str, params: dict | None = None, limite: int = 500) -> list[dict]:
        """Segue a paginação (cursor 'after') até `limite` itens."""
        itens: list[dict] = []
        params = dict(params or {})
        params.setdefault("limit", min(100, limite))
        while len(itens) < limite:
            dados = await self.get(caminho, params)
            if not isinstance(dados, dict):
                break
            itens.extend(i for i in dados.get("data", []) if isinstance(i, dict))
            depois = ((dados.get("paging") or {}).get("cursors") or {}).get("after")
            if not depois or not (dados.get("paging") or {}).get("next"):
                break
            params["after"] = depois
        return itens[:limite]
