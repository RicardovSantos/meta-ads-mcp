import asyncio
import os
import unittest

os.environ.setdefault("MCP_SECRET", "x" * 32)
os.environ.setdefault("META_ACCESS_TOKEN", "EA" + "A" * 50)
os.environ.setdefault("META_APP_SECRET", "segredo")
os.environ.setdefault("AUDITORIA_ARQUIVO", "/tmp/auditoria-teste.jsonl")

from app import server as s  # noqa: E402
from app.meta import ErroMeta, Meta, act, so_id  # noqa: E402
from app.seguranca import mascarar  # noqa: E402


def rodar(coro):
    return asyncio.run(coro)


class Utilidades(unittest.TestCase):
    def test_act(self):
        self.assertEqual(act("123"), "act_123")
        self.assertEqual(act("act_123"), "act_123")
        with self.assertRaises(ErroMeta):
            act("abc")

    def test_so_id(self):
        self.assertEqual(so_id("123"), "123")
        with self.assertRaises(ErroMeta):
            so_id("1; DROP")

    def test_periodo(self):
        a, b = s._periodo("7d")
        self.assertEqual((s.date.fromisoformat(b) - s.date.fromisoformat(a)).days, 6)
        self.assertEqual(s._periodo("", "2026-01-01", "2026-01-31"), ("2026-01-01", "2026-01-31"))
        with self.assertRaises(ErroMeta):
            s._periodo("banana")
        with self.assertRaises(ErroMeta):
            s._periodo("", "2026-02-01", "2026-01-01")

    def test_acoes_nao_soma_duplicado(self):
        linha = {"spend": "100", "actions": [
            {"action_type": "lead", "value": "10"},
            {"action_type": "onsite_conversion.lead_grouped", "value": "10"},
            {"action_type": "link_click", "value": "50"}]}
        r = s._acoes(linha)
        self.assertEqual(r["leads"], 10)
        self.assertEqual(r["custo_por_leads"], "R$ 10,00")
        self.assertEqual(r["cliques_no_link"], 50)

    def test_brl(self):
        self.assertEqual(s.brl("1234.5"), "R$ 1.234,50")
        self.assertIsNone(s.brl("x"))

    def test_mascarar_nao_esconde_key_de_cidade(self):
        d = mascarar({"key": "2490299", "access_token": "EAAB" + "x" * 50, "texto": "token EA" + "B" * 50})
        self.assertEqual(d["key"], "2490299")
        self.assertTrue(d["access_token"].startswith("••••"))
        self.assertNotIn("BBBB", d["texto"])

    def test_limite_orcamento(self):
        s._checar_orcamento(50)
        with self.assertRaises(ErroMeta):
            s._checar_orcamento(s.LIMITE_DIARIO + 1)
        with self.assertRaises(ErroMeta):
            s._checar_orcamento(0)

    def test_prova_hmac(self):
        m = Meta("tok", "seg")
        self.assertEqual(len(m._prova()), 64)

    def test_erro_explicado(self):
        msg = Meta._explicar(400, {"error": {"code": 190, "message": "expirou"}}, "GET", "me")
        self.assertIn("token expirou", msg)
        msg = Meta._explicar(400, {"error": {"code": 17, "message": "x"}}, "GET", "me")
        self.assertIn("Limite de chamadas", msg)


class Fluxos(unittest.TestCase):
    def setUp(self):
        self.chamadas = []
        self.original = (s.meta.get, s.meta.post)

        async def get(caminho, params=None):
            self.chamadas.append(("GET", caminho, params))
            if "currency" in (params or {}).get("fields", ""):
                return {"currency": "BRL", "id": "act_1"}
            return {"id": caminho, "name": "Conjunto X", "status": "PAUSED", "effective_status": "PAUSED",
                    "daily_budget": "2000", "account_id": "1"}

        async def post(caminho, corpo):
            self.chamadas.append(("POST", caminho, corpo))
            return {"success": True}

        s.meta.get, s.meta.post = get, post

    def tearDown(self):
        s.meta.get, s.meta.post = self.original

    def test_preparar_nao_executa_e_confirmar_executa(self):
        previa = rodar(s.preparar_orcamento("555", 30))
        self.assertIn("PRÉVIA — nada foi alterado", previa)
        self.assertFalse([c for c in self.chamadas if c[0] == "POST"])
        codigo = previa.split("Código: ")[1].split()[0]
        r = rodar(s.confirmar_acao(codigo))
        self.assertIn("Feito", r)
        post = [c for c in self.chamadas if c[0] == "POST"][0]
        self.assertEqual(post[2], {"daily_budget": 3000})
        # uso único
        self.assertIn("inválido", rodar(s.confirmar_acao(codigo)))

    def test_orcamento_acima_do_limite_recusado(self):
        r = rodar(s.preparar_orcamento("555", s.LIMITE_DIARIO + 10))
        self.assertTrue(r.startswith("Erro"))
        self.assertFalse(s.pendencias.listar())

    def test_campanha_nasce_pausada(self):
        previa = rodar(s.preparar_criar_campanha("1", "Teste", "OUTCOME_LEADS"))
        codigo = previa.split("Código: ")[1].split()[0]
        rodar(s.confirmar_acao(codigo))
        post = [c for c in self.chamadas if c[0] == "POST"][0]
        self.assertEqual(post[1], "act_1/campaigns")
        self.assertEqual(post[2]["status"], "PAUSED")
        self.assertIs(post[2]["is_adset_budget_sharing_enabled"], False)

    def test_arquivar_exige_irreversivel(self):
        previa = rodar(s.preparar_status("555", "ARCHIVED"))
        codigo = previa.split("Código: ")[1].split()[0]
        self.assertIn("irreversível", rodar(s.confirmar_acao(codigo)))
        self.assertIn("Feito", rodar(s.confirmar_acao(codigo, confirmo_irreversivel=True)))

    def test_anuncio_exige_https(self):
        r = rodar(s.preparar_criar_anuncio("1", "9", "Ad", "7", "texto", "http://x.com", "https://i.com/a.jpg"))
        self.assertTrue(r.startswith("Erro"))

    def test_conjunto_exige_geo(self):
        r = rodar(s.preparar_criar_conjunto("1", "8", "C", 20, "LEAD_GENERATION", {"age_min": 20}))
        self.assertIn("geo_locations", r)

    def test_ferramentas_registradas(self):
        nomes = {t.name for t in rodar(s.mcp.list_tools())}
        for n in ("status_do_servico", "contas", "desempenho", "ranking_anuncios", "pesquisar_interesses",
                  "preparar_status", "preparar_criar_anuncio", "confirmar_acao"):
            self.assertIn(n, nomes)
        self.assertGreaterEqual(len(nomes), 27)


class Confirmacao(unittest.TestCase):
    def test_codigo_expira(self):
        from app.seguranca import Pendencias

        async def nada():
            return "ok"

        p = Pendencias(validade_s=900)
        acao = p.criar("teste", {}, nada)
        acao.criada_em -= 901
        self.assertIsNone(p.retirar(acao.codigo))

    def test_cancelar_descarta(self):
        from app.seguranca import Pendencias

        async def nada():
            return "ok"

        p = Pendencias()
        acao = p.criar("teste", {}, nada)
        self.assertTrue(p.cancelar(acao.codigo))
        self.assertIsNone(p.retirar(acao.codigo))

    def test_codigo_desconhecido(self):
        self.assertIn("inválido", rodar(s.confirmar_acao("EP-ZZZZZ")))


class Http(unittest.TestCase):
    def chamar(self, caminho, cabecalhos=None):
        app = s.criar_app()
        enviado = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(m):
            enviado.append(m)

        rodar(app({"type": "http", "path": caminho, "query_string": b"", "headers": cabecalhos or [],
                   "method": "GET"}, receive, send))
        return enviado[0]["status"]

    def test_health_aberto(self):
        self.assertEqual(self.chamar("/health"), 200)

    def test_sem_segredo_404(self):
        self.assertEqual(self.chamar("/mcp"), 404)
        self.assertEqual(self.chamar("/errado/mcp"), 404)
        self.assertEqual(self.chamar("/mcp", [(b"authorization", b"Bearer errado")]), 404)

    def test_segredo_errado_de_mesmo_tamanho_404(self):
        self.assertEqual(self.chamar("/" + "y" * 32 + "/mcp"), 404)


if __name__ == "__main__":
    unittest.main()
