#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verificações locais sem dependências externas para as regras críticas do Creator Youtube.

Este primeiro conjunto cobre as correções de duração, roteiro manual, thumbnail e cadastro
preservado de canais. Ele deve ser ampliado para os demais Itens 1–22 e executado em PowerShell
nativo antes de considerar a implementação validada.
"""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def cli_default(relative: str, option: str):
    tree = ast.parse(read_text(relative), filename=relative)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "add_argument" or not node.args:
            continue
        try:
            options = [ast.literal_eval(arg) for arg in node.args if isinstance(arg, ast.Constant)]
        except (ValueError, TypeError):
            continue
        if option in options:
            for keyword in node.keywords:
                if keyword.arg == "default":
                    return ast.literal_eval(keyword.value)
    raise AssertionError(f"Opção CLI não encontrada: {relative} {option}")


class TestRegrasCriticas(unittest.TestCase):
    def test_cinco_canais_atuais_preservados(self):
        data = json.loads(read_text("content/canais.json"))
        canais = data["canais"]
        self.assertEqual(
            set(canais),
            {
                "jhonatansatiro1",
                "jhonatan-diaadia",
                "spot-the-glitch",
                "constelacao-sistemica-terapia",
                "drama-shorts-play",
            },
        )
        self.assertIn(data["canal_ativo"], canais)

    def test_intervalos_padrao_de_shorts_e_series(self):
        path = "robots/shorts_maker.py"
        self.assertEqual(cli_default(path, "--min-duration"), 75.0)
        self.assertEqual(cli_default(path, "--max-duration"), 120.0)
        self.assertEqual(cli_default(path, "--min-duration-serie"), 85.0)
        self.assertEqual(cli_default(path, "--max-duration-serie"), 120.0)

    def test_short_falha_fora_da_duracao_sem_alterar_texto_manual(self):
        source = read_text("robots/shorts_maker.py")
        self.assertIn("if dur > max_dur:", source)
        self.assertIn("if dur < min_dur:", source)
        self.assertIn("if texto_custom:", source)
        self.assertIn("não será cortado nem acelerado automaticamente", source)

    def test_intervalo_e_bloqueios_de_video_longo(self):
        source = read_text("robots/free_engine.py")
        tree = ast.parse(source, filename="robots/free_engine.py")
        constants = {
            node.targets[0].id: ast.literal_eval(node.value)
            for node in tree.body
            if isinstance(node, ast.Assign)
            and node.targets
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in {"LONGO_MIN_SEG", "LONGO_MAX_SEG"}
        }
        self.assertEqual(constants.get("LONGO_MIN_SEG"), 1860.0)
        self.assertEqual(constants.get("LONGO_MAX_SEG"), 2760.0)
        self.assertIn("dur_final < LONGO_MIN_SEG or dur_final > LONGO_MAX_SEG", source)
        self.assertIn("if total_real > teto_real and roteiro_manual:", source)

    def test_thumbnail_nos_tres_primeiros_frames_no_render_longo(self):
        source = read_text("robots/free_engine.py")
        self.assertIn("overlay=0:0:enable='lt(n,3)'", source)
        self.assertIn("injetar_thumbnail_nos_3_primeiros_frames(output_mp4", source)

    def test_agendadores_usam_duracoes_compativeis(self):
        short_scheduler = read_text("robots/agendador_grade_completa.py")
        self.assertIn('"--min-duration", "75"', short_scheduler)
        self.assertIn('"--max-duration", "120"', short_scheduler)
        long_scheduler = read_text("robots/agendador_longos_grade.py")
        self.assertIn("max_minutos: int = 46", long_scheduler)
        self.assertIn("default=46", long_scheduler)

    def test_json_de_agentes_tem_sintaxe_valida(self):
        json.loads(read_text("content/agentes-por-canal.json"))

    def test_sintaxe_python_dos_modulos_alterados(self):
        paths = (
            "robots/free_engine.py",
            "robots/shorts_maker.py",
            "robots/shorts_regras.py",
            "robots/roteiro.py",
            "robots/agendador_grade_completa.py",
            "robots/agendador_longos_grade.py",
            "robots/gerar_video.py",
            "testar_regras.py",
        )
        for relative in paths:
            with self.subTest(path=relative):
                ast.parse(read_text(relative), filename=relative)


    def test_regras_estilo_e_motor_novela_3d(self):
        from robots.novela_regras_3d import MotorNovelaVisual3D, REGRAS_ESTILO_3D, EXPRESSOES_FACIAIS_CANONICAS
        from robots.roteiro_viral import gerar_roteiro_novela_3d
        from robots.orquestrador_agentes import OrquestradorAgentes

        self.assertGreaterEqual(len(EXPRESSOES_FACIAIS_CANONICAS), 40)
        self.assertIn("regra_1_forma", REGRAS_ESTILO_3D)
        self.assertIn("regra_5_movimento_antecipado", REGRAS_ESTILO_3D)
        self.assertIn("regra_6_camera_inquieta", REGRAS_ESTILO_3D)

        # Validar roteirização de novela
        rot = gerar_roteiro_novela_3d("O Golpe do Banco", canal_id="drama-shorts-play", duracao_s=85.0)
        self.assertEqual(rot["tipo"], "novela_episodica_3d")
        self.assertTrue(rot["validacao_regras"]["regra_2_segunda_pessoa"])
        self.assertGreaterEqual(len(rot["storyboard"]), 5)

        # Validar gatilhos de palavra com antecipação (5-6 frames)
        motor = MotorNovelaVisual3D()
        palavras_mock = [
            {"word": "Imagine", "start": 0.0, "end": 0.4},
            {"word": "você", "start": 0.5, "end": 0.8},
            {"word": "dinheiro", "start": 1.2, "end": 1.6},
            {"word": "cofre", "start": 2.0, "end": 2.5}
        ]
        gatilhos = motor.gerar_mapa_gatilhos_audio(palavras_mock)
        self.assertEqual(len(gatilhos), 4)
        gatilho_dinheiro = next(g for g in gatilhos if g.palavra == "dinheiro")
        self.assertEqual(gatilho_dinheiro.expressao, "triunfo")
        self.assertEqual(gatilho_dinheiro.antecipacao_ms, 160)

        # Validar plano no orquestrador
        orc = OrquestradorAgentes("drama-shorts-play")
        plano = orc.preparar_plano_producao("O Golpe do Banco", tipo="novela")
        self.assertIn("motor_3d_novela", plano)
        self.assertEqual(len(plano["motor_3d_novela"]["subagentes_especializados"]), 6)

        # Validar Poses, Respiração Contínua, Big Face e 5 Checagens
        from robots.novela_regras_3d import (
            POSES_ESQUELETICAS_CANONICAS,
            calcular_respiracao_continua,
            aplicar_enquadramento_big_face,
            otimizar_pausas_audio,
            configurar_sonoplastia_ducking,
            executar_5_checagens_revisao_automatica
        )
        self.assertIn("apontando_acusatorio", POSES_ESQUELETICAS_CANONICAS)
        self.assertIn("maos_na_cabeca_choque", POSES_ESQUELETICAS_CANONICAS)

        # Respiração sutil maior que zero
        resp = calcular_respiracao_continua(1.0)
        self.assertIn("peito_expansao", resp)

        # Big Face ativado em reviravolta
        bf = aplicar_enquadramento_big_face(reviravolta=True)
        self.assertTrue(bf["ativo"])
        self.assertEqual(bf["tipo_enquadramento"], "big_face_dramatico")
        self.assertEqual(bf["zoom_scale"], 2.4)

        # Otimização de áudio sem silêncio
        mock_audio = [
            {"word": "O", "start": 0.0, "end": 0.2},
            {"word": "segredo", "start": 1.2, "end": 1.6}  # 1.0s de silêncio morto
        ]
        otim = otimizar_pausas_audio(mock_audio, limite_pausa_s=0.2)
        self.assertGreater(otim["economia_s"], 0.5)

        # Sonoplastia e 5 Checagens
        sono = configurar_sonoplastia_ducking()
        self.assertEqual(sono["padrao_youtube_lufs"], -14.0)
        self.assertTrue(sono["trilha_ducking_ativo"])

        rev = executar_5_checagens_revisao_automatica(rot["storyboard"], mock_audio)
        self.assertEqual(rev["status"], "aprovado")
        self.assertEqual(rev["total_testes_passados"], 5)

        # Validar Catálogo de Maquetes Modulares e Antítese Provocativa
        from robots.novela_regras_3d import (
            CENARIOS_MAQUETE_MODULARES,
            obter_maquete_cenario,
            gerar_gancho_antitese_dramatica
        )
        self.assertIn("sala_mansao_confronto", CENARIOS_MAQUETE_MODULARES)
        self.assertIn("escritorio_executivo_testamento", CENARIOS_MAQUETE_MODULARES)
        self.assertIn("galpao_abandonado_segredo", CENARIOS_MAQUETE_MODULARES)

        maq = obter_maquete_cenario("sala_mansao_confronto")
        self.assertIn("objetos_base", maq)
        self.assertIn("iluminacao", maq)

        gancho_ant = gerar_gancho_antitese_dramatica("o testamento secreto")
        self.assertTrue(any(term in gancho_ant.lower() for term in ["para", "primeiro", "antes"]))


        # Validar Motor Gerar Tudo em 1-Clique e Aceleração de Hardware
        from robots.hardware_acelerador import detectar_perfil_hardware, obter_parametros_ffmpeg_otimizados
        from robots.gerar_tudo_1_clique import executar_gerar_tudo_1_clique

        hw = detectar_perfil_hardware()
        self.assertGreaterEqual(hw["cpu_threads"], 4)
        self.assertIn("encoder_video", hw)

        ff_args = obter_parametros_ffmpeg_otimizados()
        self.assertIn("-c:v", ff_args)

        pacote = executar_gerar_tudo_1_clique("O Testamento do Milionário", canal_id="drama-shorts-play", duracao_alvo_s=85.0)
        self.assertEqual(pacote["status"], "sucesso_total")
        self.assertEqual(pacote["checagens_revisao"]["status"], "aprovado")

        # Validar Mega Catálogo Audiovisual (50+ SFX, 50+ Ambientes, 50+ VFX, 50+ Músicas)
        from robots.mega_catalogo_audiovisual import (
            CATALOGO_SFX_55,
            CATALOGO_AMBIENTES_52,
            CATALOGO_VFX_52,
            CATALOGO_TRILHAS_52,
            gerar_onda_sfx_procedural,
            gerar_trilha_monetizavel_procedural
        )
        self.assertGreaterEqual(len(CATALOGO_SFX_55), 50)
        self.assertGreaterEqual(len(CATALOGO_AMBIENTES_52), 50)
        self.assertGreaterEqual(len(CATALOGO_VFX_52), 50)
        self.assertGreaterEqual(len(CATALOGO_TRILHAS_52), 50)

        # Testar síntese matemática do SFX
        onda, _ = gerar_onda_sfx_procedural("impacto_revelacao")
        self.assertGreater(len(onda), 1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
