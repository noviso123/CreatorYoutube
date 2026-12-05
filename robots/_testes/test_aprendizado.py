#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Testes do ciclo de métricas + aprendizado (fixtures, sem rede, sem API).

Cobre: camada de dados (desempenho_canais), geração de regras
(aprendizado_roteiro), banco com fallback gracioso (bancos/aprendizado),
injeção no orquestrador (com/sem arquivo, env 0/1) e aplicação nos
4 agentes (radar, roteiro, estrategia, thumbnail).

Uso:
    python3 -m unittest robots._testes.test_aprendizado -v
    python3 robots/_testes/test_aprendizado.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

# Raiz do projeto (este arquivo vive em robots/_testes/).
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "robots"))

from robots import aprendizado_roteiro  # noqa: E402
from robots import analise_metricas  # noqa: E402
from robots import desempenho_canais  # noqa: E402
from robots.agentes import orquestrador as orquestrador_mod  # noqa: E402
from robots.agentes.bancos import aprendizado as banco_aprendizado  # noqa: E402

CANAL = "canal-teste"


def _fixture_desempenho() -> dict:
    """Desempenho com 5 vídeos: mediana 2000; 2 vencedores, 1 fraco."""
    return {
        "versao": "1.0.0",
        "atualizado_em": "2026-12-05T12:00:00+00:00",
        "janela_dias": 90,
        "fonte": "mock",
        "canais": {
            CANAL: {
                "canal_id": CANAL,
                "status": "OK",
                "janela_dias": 90,
                "periodo": {"inicio": "2026-09-07", "fim": "2026-12-03"},
                "totais_28d": {"views": 5000, "minutos_assistidos": 4000,
                               "duracao_media_s": 40, "likes": 100, "comentarios": 10,
                               "compartilhamentos": 5, "inscritos_ganhos": 20,
                               "inscritos_perdidos": 2, "inscritos_liquidos": 18},
                "totais_90d": {"views": 21600, "minutos_assistidos": 15000,
                               "duracao_media_s": 42, "likes": 400, "comentarios": 40,
                               "compartilhamentos": 20, "inscritos_ganhos": 80,
                               "inscritos_perdidos": 5, "inscritos_liquidos": 75},
                "serie_diaria_28d": [
                    {"dia": "2026-11-30", "views": 500, "minutos_assistidos": 300, "inscritos_ganhos": 4},
                    {"dia": "2026-12-01", "views": 700, "minutos_assistidos": 420, "inscritos_ganhos": 6},
                    {"dia": "2026-12-03", "views": 900, "minutos_assistidos": 540, "inscritos_ganhos": 9},
                    {"dia": "2026-12-06", "views": 1200, "minutos_assistidos": 720, "inscritos_ganhos": 12},
                ],
                "videos": [
                    {"videoId": "VID_A", "titulo": "Dólar alto no Brasil: a verdade que esconderam",
                     "tema": "Dólar alto no Brasil", "tipo": "shorts", "duracao_seg": 90,
                     "views": 10000, "minutos_assistidos": 9000, "duracao_media_s": 54,
                     "retencao_pct": 62, "likes": 400, "comentarios": 80,
                     "compartilhamentos": 30, "engajamento": 5.1, "inscritos_ganhos": 120},
                    {"videoId": "VID_B", "titulo": "Dólar alto no Brasil vai subir ainda mais?",
                     "tema": "Dólar alto no Brasil", "tipo": "shorts", "duracao_seg": 100,
                     "views": 8000, "minutos_assistidos": 6000, "duracao_media_s": 45,
                     "retencao_pct": 55, "likes": 300, "comentarios": 40,
                     "compartilhamentos": 10, "engajamento": 4.4, "inscritos_ganhos": 60},
                    {"videoId": "VID_C", "titulo": "Moeda fraca e o preço do pão",
                     "tema": "Moeda fraca e o preço do pão", "tipo": "shorts", "duracao_seg": 95,
                     "views": 2000, "minutos_assistidos": 1200, "duracao_media_s": 36,
                     "retencao_pct": 45, "likes": 60, "comentarios": 10,
                     "compartilhamentos": 5, "engajamento": 3.8, "inscritos_ganhos": 8},
                    {"videoId": "VID_D", "titulo": "Inflação e o mercado de ações",
                     "tema": "Inflação e o mercado de ações", "tipo": "shorts", "duracao_seg": 110,
                     "views": 1500, "minutos_assistidos": 900, "duracao_media_s": 36,
                     "retencao_pct": 40, "likes": 40, "comentarios": 5,
                     "compartilhamentos": 2, "engajamento": 3.1, "inscritos_ganhos": 4},
                    {"videoId": "VID_E", "titulo": "Taxa de juros e o fim do mundo",
                     "tema": "Taxa de juros e o fim do mundo", "tipo": "shorts", "duracao_seg": 80,
                     "views": 100, "minutos_assistidos": 40, "duracao_media_s": 12,
                     "retencao_pct": 18, "likes": 2, "comentarios": 0,
                     "compartilhamentos": 0, "engajamento": 2.0, "inscritos_ganhos": 0},
                ],
                "videos_truncados": False,
            }
        },
    }


def _fixture_historico() -> list[dict]:
    return [
        {"videoId": "VID_A", "tema": "Dólar alto no Brasil", "prefixo": "Quem é",
         "tipo": "shorts", "titulo": "Dólar alto no Brasil: a verdade que esconderam",
         "canal_id": CANAL, "data": "2026-11-20"},
        {"videoId": "VID_B", "tema": "Dólar alto no Brasil", "prefixo": "Quem é",
         "tipo": "shorts", "titulo": "Dólar alto no Brasil vai subir ainda mais?",
         "canal_id": CANAL, "data": "2026-11-21"},
        {"videoId": "VID_C", "tema": "Moeda fraca e o preço do pão", "prefixo": "Quem é",
         "tipo": "shorts", "titulo": "Moeda fraca e o preço do pão",
         "canal_id": CANAL, "data": "2026-11-22"},
        {"videoId": "VID_D", "tema": "Inflação e o mercado de ações", "prefixo": "Quem é",
         "tipo": "shorts", "titulo": "Inflação e o mercado de ações",
         "canal_id": CANAL, "data": "2026-11-23"},
        {"videoId": "VID_E", "tema": "Taxa de juros e o fim do mundo", "prefixo": "Quem é",
         "tipo": "shorts", "titulo": "Taxa de juros e o fim do mundo",
         "canal_id": CANAL, "data": "2026-11-24"},
    ]


def _escrever_content(tmp: Path, desempenho=None, historico=None, canais=None) -> Path:
    content = tmp / "content"
    content.mkdir(parents=True, exist_ok=True)
    if desempenho is not None:
        (content / "desempenho-canais.json").write_text(
            json.dumps(desempenho, ensure_ascii=False, indent=2), encoding="utf-8")
    if historico is not None:
        (content / "historico-temas.json").write_text(
            json.dumps(historico, ensure_ascii=False, indent=2), encoding="utf-8")
    if canais is not None:
        (content / "canais.json").write_text(
            json.dumps(canais, ensure_ascii=False, indent=2), encoding="utf-8")
    return content


def _aprendizado_fixture() -> dict:
    """Aprendizado de teste (mesma forma do gerado por aprendizado_roteiro)."""
    return {
        "canal_id": CANAL,
        "videos_analisados": 5,
        "videos_com_views": 5,
        "mediana_views": 2000.0,
        "dados_insuficientes": False,
        "temas_vencedores": [{"videoId": "VID_A", "tema": "Dólar alto no Brasil",
                              "titulo": "Dólar alto no Brasil: a verdade que esconderam",
                              "tipo": "shorts", "views": 10000, "retencao_pct": 62,
                              "engajamento": 5.1, "duracao_media_s": 54}],
        "temas_fracos": [{"videoId": "VID_E", "tema": "Taxa de juros e o fim do mundo",
                          "titulo": "Taxa de juros e o fim do mundo",
                          "tipo": "shorts", "views": 100, "retencao_pct": 18,
                          "engajamento": 2.0, "duracao_media_s": 12}],
        "evitar_temas": ["taxa de juros e o fim do mundo", "taxa", "juros", "mundo"],
        "angulos_vencedores": ["alerta"],
        "ganchos_vencedores": ["{tema}: a verdade escondida"],
        "titulos_modelo": ["{tema} — A Verdade Revelada"],
        "headlines_modelo": ["{curto} REVELADO"],
        "duracao_ideal_seg": {"short": [90, 100], "longo": [1860, 2760]},
        "melhores_dias_semana": ["domingo", "quinta", "terça"],
        "horarios_sugeridos": ["19:00"],
        "regras": ["Melhor vídeo: 'Dólar alto no Brasil: a verdade que esconderam' com 10000 views."],
        "gerado_em": "2026-12-05T12:00:00+00:00",
        "fonte": "content/aprendizado-canais.json",
        "desatualizado": False,
    }


class TestDesempenhoCanais(unittest.TestCase):
    def test_sem_arquivo_devolve_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(desempenho_canais.carregar_desempenho(Path(tmp)))
            self.assertEqual(desempenho_canais.carregar_historico(Path(tmp)), [])

    def test_join_com_historico_e_resumo(self):
        with tempfile.TemporaryDirectory() as tmp:
            content = _escrever_content(Path(tmp), _fixture_desempenho(), _fixture_historico())
            dados = desempenho_canais.carregar_desempenho(content)
            self.assertIsNotNone(dados)
            videos = desempenho_canais.videos_com_desempenho(dados, desempenho_canais.carregar_historico(content))
            self.assertEqual(len(videos), 5)
            por_id = {v["videoId"]: v for v in videos}
            self.assertEqual(por_id["VID_A"]["tema"], "Dólar alto no Brasil")
            self.assertEqual(por_id["VID_A"]["prefixo"], "Quem é")
            self.assertEqual(por_id["VID_A"]["views"], 10000)
            resumo = desempenho_canais.resumo_canal(dados, CANAL)
            self.assertEqual(resumo["mediana_views"], 2000.0)
            self.assertEqual(resumo["videos"], 5)
            self.assertEqual(desempenho_canais.resumo_canal(dados, "inexistente")["status"], "sem_dados")

    def test_normalizar_tema(self):
        self.assertEqual(desempenho_canais.normalizar_tema("Dólar Alto!  "), "dolar alto")
        self.assertEqual(desempenho_canais.normalizar_tema("Taxa de Juros"), "taxa de juros")


class TestAprendizadoRoteiro(unittest.TestCase):
    def test_gerar_aprendizado_da_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            content = _escrever_content(
                Path(tmp), _fixture_desempenho(), _fixture_historico(),
                {"canais": {CANAL: {"id": CANAL, "horarios": ["19:00"]}}})
            doc = aprendizado_roteiro.gerar_aprendizado(content)
            info = doc["canais"][CANAL]
            self.assertFalse(info["dados_insuficientes"])
            self.assertEqual(info["mediana_views"], 2000.0)
            # Vencedores: >= 2x mediana (10000 e 8000); fraco: <= 0,5x (100).
            self.assertEqual([v["videoId"] for v in info["temas_vencedores"]], ["VID_A", "VID_B"])
            self.assertEqual([v["videoId"] for v in info["temas_fracos"]], ["VID_E"])
            # Evitar: tema normalizado do fraco + palavras-chave.
            self.assertIn("taxa de juros e o fim do mundo", info["evitar_temas"])
            # Ângulo vencedor: prefixo mais comum entre os vencedores.
            self.assertEqual(info["angulos_vencedores"], ["Quem é"])
            # Modelo de gancho/título com {tema} (tema aparece no título).
            self.assertIn("{tema}: a verdade que esconderam", info["ganchos_vencedores"])
            self.assertIn("{tema}: a verdade que esconderam", info["titulos_modelo"])
            # Duração ideal: faixa [mín, máx] dos vencedores (90 e 100) -> [90, 100].
            self.assertEqual(info["duracao_ideal_seg"]["short"], [90, 100])
            # Melhores dias: domingo (1200), quinta (900), terça (700).
            self.assertEqual(info["melhores_dias_semana"], ["domingo", "quinta", "terça"])
            # Horários vêm de canais.json (a API não tem hora).
            self.assertEqual(info["horarios_sugeridos"], ["19:00"])

    def test_tema_vencedor_nunca_vai_para_evitar(self):
        # Mesmo tema do vencedor, com vídeo fraco: o sinal é ambíguo e o
        # tema NÃO pode ser bloqueado (ele já deu o melhor vídeo do canal).
        with tempfile.TemporaryDirectory() as tmp:
            des = _fixture_desempenho()
            fraco_mesmo_tema = dict(des["canais"][CANAL]["videos"][4])
            fraco_mesmo_tema.update({
                "videoId": "VID_F", "tema": "Dólar alto no Brasil",
                "titulo": "Dólar alto no Brasil: flopou", "views": 50,
            })
            des["canais"][CANAL]["videos"].append(fraco_mesmo_tema)
            hist = _fixture_historico() + [{
                "videoId": "VID_F", "tema": "Dólar alto no Brasil", "prefixo": "Quem é",
                "tipo": "shorts", "titulo": "Dólar alto no Brasil: flopou",
                "canal_id": CANAL, "data": "2026-11-25"}]
            content = _escrever_content(Path(tmp), des, hist)
            info = aprendizado_roteiro.gerar_aprendizado(content)["canais"][CANAL]
            self.assertIn("VID_F", [v["videoId"] for v in info["temas_fracos"]])
            self.assertNotIn("dolar alto no brasil", info["evitar_temas"])
            self.assertIn("taxa de juros e o fim do mundo", info["evitar_temas"])

    def test_dados_insuficientes_com_poucos_videos(self):
        with tempfile.TemporaryDirectory() as tmp:
            des = _fixture_desempenho()
            des["canais"][CANAL]["videos"] = des["canais"][CANAL]["videos"][:2]
            content = _escrever_content(Path(tmp), des, _fixture_historico())
            info = aprendizado_roteiro.gerar_aprendizado(content)["canais"][CANAL]
            self.assertTrue(info["dados_insuficientes"])
            self.assertEqual(info["temas_vencedores"], [])

    def test_sem_desempenho_gera_estrutura_vazia(self):
        with tempfile.TemporaryDirectory() as tmp:
            content = _escrever_content(Path(tmp), None, _fixture_historico())
            doc = aprendizado_roteiro.gerar_aprendizado(content)
            self.assertEqual(doc["canais"], {})
            self.assertEqual(doc["resumo"]["canais_com_dados"], 0)

    def test_modelo_de_titulo_sem_tema_no_titulo(self):
        self.assertIsNone(aprendizado_roteiro._modelo_de_titulo("Um título qualquer", "Tema ausente"))
        self.assertEqual(
            aprendizado_roteiro._modelo_de_titulo("Dólar alto no Brasil: a verdade", "Dólar alto no Brasil"),
            "{tema}: a verdade")

    def test_headline_modelo_com_curto(self):
        # Palavras do tema viram {curto}; o padrão ("REVELADO") fica.
        self.assertEqual(
            aprendizado_roteiro._headline_de_titulo(
                "Dólar alto no Brasil revelado", "Dólar alto no Brasil"),
            "{curto} REVELADO")
        # Sem palavra de padrão fora do tema, não há modelo que transfira.
        self.assertIsNone(aprendizado_roteiro._headline_de_titulo("Dólar alto no Brasil", "Dólar alto no Brasil"))


class TestBancoAprendizado(unittest.TestCase):
    def test_sem_arquivo_devolve_vazio_e_nunca_levanta(self):
        with tempfile.TemporaryDirectory() as tmp:
            banco_aprendizado.APRENDIZADO_PATH = Path(tmp) / "inexistente.json"  # noqa: SLF001
            banco_aprendizado._CACHE.clear()  # noqa: SLF001
            try:
                apr = banco_aprendizado.carregar_aprendizado(CANAL)
                self.assertTrue(apr["dados_insuficientes"])
                self.assertEqual(banco_aprendizado.ganchos_preferidos(apr), [])
                self.assertEqual(banco_aprendizado.temas_a_evitar(apr), [])
                self.assertEqual(banco_aprendizado.duracao_ideal_seg(apr, "short"), [75, 120])
                self.assertIsNone(banco_aprendizado.tema_proibido_pelo_aprendizado("qualquer tema", apr))
                self.assertEqual(banco_aprendizado.tema_proibido_pelo_aprendizado("qualquer tema", None), None)
            finally:
                banco_aprendizado.APRENDIZADO_PATH = (  # noqa: SLF001
                    banco_aprendizado.ROOT / "content" / "aprendizado-canais.json")
                banco_aprendizado._CACHE.clear()  # noqa: SLF001

    def test_carrega_do_arquivo_e_detecta_tema_proibido(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "aprendizado-canais.json"
            caminho.write_text(json.dumps({
                "versao": "1.0.0", "gerado_em": "2026-12-05T12:00:00+00:00",
                "canais": {CANAL: _aprendizado_fixture()},
            }, ensure_ascii=False), encoding="utf-8")
            banco_aprendizado.APRENDIZADO_PATH = caminho  # noqa: SLF001
            banco_aprendizado._CACHE.clear()  # noqa: SLF001
            try:
                apr = banco_aprendizado.carregar_aprendizado(CANAL)
                self.assertFalse(apr["dados_insuficientes"])
                self.assertEqual(banco_aprendizado.ganchos_preferidos(apr), ["{tema}: a verdade escondida"])
                self.assertEqual(banco_aprendizado.titulos_modelo(apr), ["{tema} — A Verdade Revelada"])
                self.assertEqual(banco_aprendizado.headlines_modelo(apr), ["{curto} REVELADO"])
                self.assertEqual(banco_aprendizado.duracao_ideal_seg(apr, "short"), [90, 100])
                self.assertEqual(
                    banco_aprendizado.tema_proibido_pelo_aprendizado("Taxa de Juros e o Fim do Mundo", apr),
                    "taxa de juros e o fim do mundo")
                self.assertIsNone(banco_aprendizado.tema_proibido_pelo_aprendizado("Dólar alto no Brasil", apr))
                # Canal ausente no arquivo -> vazio.
                self.assertTrue(banco_aprendizado.carregar_aprendizado("outro")["dados_insuficientes"])
            finally:
                banco_aprendizado.APRENDIZADO_PATH = (  # noqa: SLF001
                    banco_aprendizado.ROOT / "content" / "aprendizado-canais.json")
                banco_aprendizado._CACHE.clear()  # noqa: SLF001


class TestOrquestradorAprendizado(unittest.TestCase):
    def setUp(self):
        self._orig = orquestrador_mod.carregar_aprendizado
        self._env_orig = os.environ.get("VIDEO_MAKER_APRENDIZADO")

    def tearDown(self):
        orquestrador_mod.carregar_aprendizado = self._orig
        if self._env_orig is None:
            os.environ.pop("VIDEO_MAKER_APRENDIZADO", None)
        else:
            os.environ["VIDEO_MAKER_APRENDIZADO"] = self._env_orig

    def test_env_0_desliga_e_env_1_liga(self):
        os.environ["VIDEO_MAKER_APRENDIZADO"] = "0"
        self.assertFalse(orquestrador_mod.OrquestradorCentral(CANAL).usar_aprendizado)
        os.environ["VIDEO_MAKER_APRENDIZADO"] = "1"
        self.assertTrue(orquestrador_mod.OrquestradorCentral(CANAL).usar_aprendizado)
        os.environ.pop("VIDEO_MAKER_APRENDIZADO", None)
        self.assertTrue(orquestrador_mod.OrquestradorCentral(CANAL).usar_aprendizado)
        # Parâmetro explícito vence a variável.
        os.environ["VIDEO_MAKER_APRENDIZADO"] = "0"
        self.assertTrue(orquestrador_mod.OrquestradorCentral(CANAL, usar_aprendizado=True).usar_aprendizado)

    def test_sem_aprendizado_pipeline_igual_a_antes(self):
        orquestrador_mod.carregar_aprendizado = lambda canal_id: dict(banco_aprendizado.APRENDIZADO_VAZIO)
        orc = orquestrador_mod.OrquestradorCentral(CANAL, usar_aprendizado=True)
        rel = orc.executar_pipeline_harmonizado("Dólar alto no Brasil", tipo="short")
        self.assertEqual(rel["status"], "concluido")
        self.assertFalse(rel["aprendizado_aplicado"])
        self.assertEqual(rel["aprendizado_fonte"], "nenhuma")

    def test_com_aprendizado_aplica_nos_4_agentes(self):
        orquestrador_mod.carregar_aprendizado = lambda canal_id: dict(_aprendizado_fixture())
        orc = orquestrador_mod.OrquestradorCentral(CANAL, usar_aprendizado=True)
        # Short: radar, roteiro e thumbnail (a cadeia de short não tem estrategia).
        rel = orc.executar_pipeline_harmonizado(
            "Dólar alto no Brasil", tipo="short",
            tendencias=[{"tema": "Taxa de juros e o fim do mundo", "fonte": "teste"},
                        {"tema": "Dólar alto no Brasil", "fonte": "teste"}])
        self.assertEqual(rel["status"], "concluido")
        self.assertTrue(rel["aprendizado_aplicado"])
        self.assertEqual(rel["aprendizado_fonte"], "content/aprendizado-canais.json")
        resultados = rel["resultados"]
        # Radar: tema fraco filtrado; sobra só o tema bom.
        temas_radar = [t["tema"] for t in (resultados.get("radar") or {}).get("temas") or []]
        self.assertNotIn("Taxa de juros e o fim do mundo", temas_radar)
        self.assertIn("Dólar alto no Brasil", temas_radar)
        # Roteiro: gancho do Short substituído pelo modelo aprendido.
        blocos = ((resultados.get("roteiro") or {}).get("roteiro") or {}).get("blocos") or []
        gancho = next((b for b in blocos if b.get("fase") == "gancho"), None)
        self.assertIsNotNone(gancho)
        self.assertEqual(gancho["texto"], "Dólar alto no Brasil: a verdade escondida")
        # Thumbnail: headline aprendida com {curto} formatado.
        self.assertEqual((resultados.get("thumbnail") or {}).get("headline"),
                         "DÓLAR ALTO BRASIL REVELADO")
        # Longo: a cadeia inclui estrategia — título aprendido em primeiro.
        rel_longo = orc.executar_pipeline_harmonizado("Dólar alto no Brasil", tipo="longo")
        self.assertEqual(rel_longo["status"], "concluido")
        self.assertTrue(rel_longo["aprendizado_aplicado"])
        self.assertEqual((rel_longo["resultados"].get("estrategia") or {}).get("titulo"),
                         "Dólar alto no Brasil — A Verdade Revelada")

    def test_usar_aprendizado_false_nao_injeta(self):
        orquestrador_mod.carregar_aprendizado = lambda canal_id: dict(_aprendizado_fixture())
        orc = orquestrador_mod.OrquestradorCentral(CANAL, usar_aprendizado=False)
        rel = orc.executar_pipeline_harmonizado("Dólar alto no Brasil", tipo="short")
        self.assertFalse(rel["aprendizado_aplicado"])
        blocos = ((rel["resultados"].get("roteiro") or {}).get("roteiro") or {}).get("blocos") or []
        gancho = next((b for b in blocos if b.get("fase") == "gancho"), None)
        self.assertIsNotNone(gancho)
        self.assertNotEqual(gancho["texto"], "Dólar alto no Brasil: a verdade escondida")


class TestAnaliseMetricasComDesempenho(unittest.TestCase):
    def test_r7_some_e_r8_r9_aparecem_com_dados(self):
        with tempfile.TemporaryDirectory() as tmp:
            content = _escrever_content(Path(tmp), _fixture_desempenho(), _fixture_historico())
            rel = analise_metricas.analisar(content)
            self.assertTrue(rel["desempenho"]["presente"])
            self.assertFalse(rel["limites"]["sem_dados_de_desempenho"])
            regras = {r["regra"] for r in rel["recomendacoes"]}
            self.assertNotIn("R7", regras)
            self.assertIn("R8", regras)
            self.assertIn("R9", regras)  # há desempenho mas nenhum aprendizado gerado
            r8 = next(r for r in rel["recomendacoes"] if r["regra"] == "R8")
            self.assertEqual(r8["canal"], CANAL)
            self.assertEqual(r8["evidencia"]["melhor"]["videoId"], "VID_A")

    def test_r7_presente_sem_dados(self):
        with tempfile.TemporaryDirectory() as tmp:
            content = _escrever_content(Path(tmp), None, _fixture_historico())
            rel = analise_metricas.analisar(content)
            self.assertFalse(rel["desempenho"]["presente"])
            self.assertTrue(rel["limites"]["sem_dados_de_desempenho"])
            self.assertIn("R7", {r["regra"] for r in rel["recomendacoes"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
