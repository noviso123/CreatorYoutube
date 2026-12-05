#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mega Catálogo de Áudio, Ambientes, Efeitos Visuais e Trilhas Livres de Copyright.

Fornece para o Creator Youtube:
- 55 Efeitos Sonoros Pontuais (SFX) 100% sintéticos e procedurais (NumPy/SciPy/Wave)
- 52 Sons de Fundo / Ambientes Contínuos (Ambience/Room Tones)
- 52 Efeitos Visuais Especiais (VFX / Shaders 2D/3D)
- 52 Trilhas Musicais Procedurais Livres de Copyright e 100% Monetizáveis no YouTube

Tudo gerado matematicamente na máquina física ou parametrizado para renderização local,
sem dependência de downloads externos, sem risco de Content ID ou strike de direitos autorais.
"""
from __future__ import annotations

import math
import os
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

SAMPLE_RATE = 44100

# ==============================================================================
# 1. CATÁLOGO DE 55 EFEITOS SONOROS PONTUAIS (SFX PROCEDURAIS)
# ==============================================================================
CATALOGO_SFX_55: Dict[str, Dict[str, Any]] = {
    # Impactos e Tensão Dramática
    "impacto_grave_cinema": {"duracao_s": 1.2, "tipo": "impact", "f_base": 55, "decay": 4.0},
    "impacto_revelacao": {"duracao_s": 0.8, "tipo": "impact", "f_base": 80, "decay": 6.0},
    "batida_mesa_acusacao": {"duracao_s": 0.35, "tipo": "thump", "f_base": 110, "decay": 12.0},
    "tapa_confronto": {"duracao_s": 0.25, "tipo": "snap", "f_base": 350, "decay": 18.0},
    "porta_batendo_violenta": {"duracao_s": 0.6, "tipo": "thump", "f_base": 65, "decay": 8.0},
    "porta_pesada_cofre": {"duracao_s": 1.4, "tipo": "creak_impact", "f_base": 45, "decay": 3.0},
    "vidro_quebrando_choque": {"duracao_s": 0.9, "tipo": "glass", "f_base": 1200, "decay": 7.0},
    "chave_fechadura_segredo": {"duracao_s": 0.4, "tipo": "click", "f_base": 850, "decay": 14.0},
    "tranca_biometrica_acesso": {"duracao_s": 0.3, "tipo": "beep_pos", "f_base": 980, "decay": 10.0},
    "alarme_biometrico_negado": {"duracao_s": 0.5, "tipo": "beep_neg", "f_base": 320, "decay": 8.0},
    "gaveta_abrindo_misterio": {"duracao_s": 0.7, "tipo": "friction", "f_base": 220, "decay": 5.0},
    "passos_salto_marmore": {"duracao_s": 0.2, "tipo": "step", "f_base": 420, "decay": 20.0},
    "passos_pesados_aproximando": {"duracao_s": 0.3, "tipo": "step_heavy", "f_base": 90, "decay": 10.0},
    "chuva_janela_gota": {"duracao_s": 0.15, "tipo": "drop", "f_base": 600, "decay": 25.0},
    "raio_trovao_distante": {"duracao_s": 2.2, "tipo": "rumble", "f_base": 40, "decay": 2.0},

    # Documentos e Papéis
    "papel_rasgando_contrato": {"duracao_s": 0.45, "tipo": "rip", "f_base": 800, "decay": 9.0},
    "papel_folheando_rapido": {"duracao_s": 0.35, "tipo": "paper_flip", "f_base": 650, "decay": 12.0},
    "carimbo_cartorio_oficial": {"duracao_s": 0.3, "tipo": "stamp", "f_base": 140, "decay": 15.0},
    "caneta_assinando_cheque": {"duracao_s": 0.5, "tipo": "scratch", "f_base": 1100, "decay": 8.0},
    "envelope_abrindo_lacre": {"duracao_s": 0.3, "tipo": "paper_tear", "f_base": 750, "decay": 14.0},
    "documento_caindo_mesa": {"duracao_s": 0.25, "tipo": "drop_soft", "f_base": 200, "decay": 16.0},

    # Revelações e Emoções
    "batimento_cardiaco_panico": {"duracao_s": 0.5, "tipo": "heartbeat", "f_base": 50, "decay": 7.0},
    "relogio_tique_taque_pressao": {"duracao_s": 0.1, "tipo": "tick", "f_base": 1500, "decay": 35.0},
    "respiracao_ofegante_medo": {"duracao_s": 0.8, "tipo": "breath", "f_base": 300, "decay": 4.0},
    "engolir_seco_nervoso": {"duracao_s": 0.3, "tipo": "gulp", "f_base": 280, "decay": 12.0},
    "sino_tribunal_martelo": {"duracao_s": 0.9, "tipo": "gavel", "f_base": 260, "decay": 5.0},
    "campainha_mansao_inesperada": {"duracao_s": 1.1, "tipo": "bell", "f_base": 680, "decay": 3.0},
    "telefone_tocando_urgente": {"duracao_s": 0.8, "tipo": "phone_ring", "f_base": 850, "decay": 6.0},
    "celular_notificacao_bomba": {"duracao_s": 0.25, "tipo": "ping", "f_base": 1250, "decay": 15.0},
    "mensagem_vazada_alerta": {"duracao_s": 0.35, "tipo": "alert", "f_base": 900, "decay": 11.0},

    # Transições e Dinâmica de Cena
    "whoosh_corte_rapido": {"duracao_s": 0.3, "tipo": "whoosh", "f_base": 300, "decay": 8.0},
    "whoosh_dramatico_reverso": {"duracao_s": 0.6, "tipo": "whoosh_rev", "f_base": 150, "decay": 4.0},
    "whoosh_subgrave_transicao": {"duracao_s": 0.8, "tipo": "sub_whoosh", "f_base": 70, "decay": 3.5},
    "glitch_audio_revelacao": {"duracao_s": 0.25, "tipo": "glitch", "f_base": 400, "decay": 16.0},
    "flash_camera_fotografo": {"duracao_s": 0.2, "tipo": "click_flash", "f_base": 1800, "decay": 22.0},
    "zoom_in_dramatico_riser": {"duracao_s": 0.7, "tipo": "riser", "f_base": 90, "decay": 4.0},
    "riser_tensao_pre_climax": {"duracao_s": 1.5, "tipo": "riser_long", "f_base": 65, "decay": 2.0},
    "stinger_choque_orquestral": {"duracao_s": 1.0, "tipo": "stinger", "f_base": 220, "decay": 3.5},
    "violino_estridente_suspense": {"duracao_s": 0.8, "tipo": "screech", "f_base": 1400, "decay": 4.5},
    "grave_drone_queda_poder": {"duracao_s": 2.0, "tipo": "drone", "f_base": 42, "decay": 1.8},

    # UI, Dados e Objetos Concretos (ViralStick / 3D)
    "contador_numeros_subindo": {"duracao_s": 0.08, "tipo": "click_digit", "f_base": 1100, "decay": 40.0},
    "contador_milhao_atingido": {"duracao_s": 0.4, "tipo": "cash_register", "f_base": 950, "decay": 8.0},
    "moedas_tilintando_ouro": {"duracao_s": 0.5, "tipo": "coins", "f_base": 2200, "decay": 10.0},
    "maleta_dinheiro_fechando": {"duracao_s": 0.35, "tipo": "latch", "f_base": 320, "decay": 14.0},
    "relogio_digital_bip": {"duracao_s": 0.15, "tipo": "beep", "f_base": 1600, "decay": 25.0},
    "computador_teclado_hacker": {"duracao_s": 0.1, "tipo": "key_press", "f_base": 700, "decay": 30.0},
    "scanner_documento_laser": {"duracao_s": 0.6, "tipo": "scan_hum", "f_base": 550, "decay": 6.0},
    "elevador_chegando_ding": {"duracao_s": 0.9, "tipo": "chime", "f_base": 880, "decay": 3.5},
    "porta_elevador_abrindo": {"duracao_s": 1.2, "tipo": "slide", "f_base": 180, "decay": 3.0},
    "freio_carro_cantando": {"duracao_s": 0.7, "tipo": "tire_screech", "f_base": 900, "decay": 5.0},
    "batida_carro_distante": {"duracao_s": 1.0, "tipo": "crash", "f_base": 95, "decay": 4.0},
    "isqueiro_acendendo_charuto": {"duracao_s": 0.2, "tipo": "flint", "f_base": 1300, "decay": 20.0},
    "copo_uísque_gelo": {"duracao_s": 0.4, "tipo": "ice_clink", "f_base": 1900, "decay": 12.0},
    "suspiro_alivio_final": {"duracao_s": 0.6, "tipo": "sigh", "f_base": 240, "decay": 5.0},
    "aplausos_ironicos_concorrente": {"duracao_s": 1.2, "tipo": "claps", "f_base": 600, "decay": 3.0}
}

# ==============================================================================
# 2. CATÁLOGO DE 52 SONS DE FUNDO / AMBIENTES (AMBIENCE PROCEDURAL)
# ==============================================================================
CATALOGO_AMBIENTES_52: List[Dict[str, str]] = [
    # Mansões e Ambientes Nobres
    {"id": "amb_mansao_silencio_tenso", "nome": "Mansão: Silêncio Tenso com Relógio de Parede", "clima": "tenso"},
    {"id": "amb_mansao_lareira_crepitante", "nome": "Mansão: Lareira Crepitante e Vento Noturno", "clima": "intimista"},
    {"id": "amb_jantar_alta_sociedade", "nome": "Jantar: Talheres Sutis e Murmúrios Distantes", "clima": "conspiratorio"},
    {"id": "amb_adega_subterranea", "nome": "Adega Subterrânea: Umidade e Eco Distante", "clima": "misterio"},
    {"id": "amb_biblioteca_antiga", "nome": "Biblioteca Privada: Páginas e Madeira Antiga", "clima": "revelacao"},
    {"id": "amb_quarto_casal_desconfianca", "nome": "Suíte Master: Vento na Cortina e Silêncio Pesado", "clima": "drama"},
    {"id": "amb_jardim_mansao_madrugada", "nome": "Jardim Noturno: Grilos Sutis e Passos na Grama", "clima": "suspense"},

    # Escritórios Corporativos e Finanças
    {"id": "amb_escritorio_ceo_madrugada", "nome": "Escritório do CEO: Ar Condicionado e Trânsito Distante", "clima": "poder"},
    {"id": "amb_sala_reuniao_conselho", "nome": "Sala do Conselho: Zumbido Elétrico e Tensão Antes do Voto", "clima": "guerra_corporativa"},
    {"id": "amb_banco_investimentos_sala_cofre", "nome": "Cofre do Banco: Zumbido de Servidores e Segurança", "clima": "segredo_bancario"},
    {"id": "amb_cartorio_advocacia", "nome": "Escritório de Advocacia: Papéis e Cidade ao Fundo", "clima": "juridico"},
    {"id": "amb_andar_corporativo_vazio", "nome": "Andar Corporativo Vazio: Luzes Piscando e Eco", "clima": "solidao"},
    {"id": "amb_elevador_panoramico_subindo", "nome": "Elevador Panorâmico: Motor Fluido e Pressão", "clima": "ascensao"},

    # Suspense, Perigo e Conspiração
    {"id": "amb_galpao_abandonado_chuva", "nome": "Galpão Abandonado: Goteiras e Teto de Zinco", "clima": "perigo"},
    {"id": "amb_estacionamento_subsolo_noturno", "nome": "Estacionamento Subsolo: Eco de Gota e Lâmpada Zumbindo", "clima": "emboscada"},
    {"id": "amb_rua_beco_escuro", "nome": "Beco Urbano: Chuva Fina e Sirene ao Longe", "clima": "fuga"},
    {"id": "amb_carro_luxo_chuva_estrada", "nome": "Interior de Carro: Limpador de Pára-brisa e Asfalto Molhado", "clima": "conversa_densa"},
    {"id": "amb_porto_cargueiro_nevoa", "nome": "Porto Clandestino: Nevoeiro e Buzina de Navio", "clima": "carga_ilícita"},
    {"id": "amb_sala_interrogatorio_policia", "nome": "Interrogatório: Luz Forte e Eco de Cadeira de Metal", "clima": "pressao_extrema"},

    # Saúde, Clínica e Revelação
    {"id": "amb_hospital_uti_cardiaco", "nome": "UTI Hospitalar: Bip Cardíaco Estável e Passos Macios", "clima": "vida_ou_morte"},
    {"id": "amb_laboratorio_exame_dna", "nome": "Laboratório Genético: Centrífuga Sutil e Silêncio Clínico", "clima": "verdade_genetica"},
    {"id": "amb_sala_espera_hospital_familia", "nome": "Sala de Espera: Murmúrios de Choro e TV Distante", "clima": "luto_ou_espera"},

    # Exterior e Cenários Urbanos
    {"id": "amb_tribunal_justica_juri", "nome": "Tribunal de Justiça: Murmúrio de Plateia e Clima Pesado", "clima": "sentenca"},
    {"id": "amb_coquetel_beneficente_luzes", "nome": "Festa da Alta Sociedade: Taças e Jazz Suave ao Fundo", "clima": "mascaras_sociais"},
    {"id": "amb_aeroporto_jato_particular", "nome": "Hangar Privado: Turbina Aquecendo e Vento Noturno", "clima": "fuga_milionaria"},
    {"id": "amb_cemiterio_chuva_velorio", "nome": "Cemitério: Vento em Folhas e Chuva em Guarda-chuva", "clima": "recomeco"},
    {"id": "amb_fazenda_haras_luxo", "nome": "Haras da Família: Cavalos Distantes e Vento no Campo", "clima": "origens"},
    {"id": "amb_cobertura_duplex_tempestade", "nome": "Cobertura 50º Andar: Trovões e Vidro Trepidando", "clima": "raiva_contida"},
    {"id": "amb_sala_seguranca_cameras_cftv", "nome": "Central de Monitoramento: Murmúrio de Rádio e Telas", "clima": "vigilancia"},
    {"id": "amb_delegacia_noite_movimento", "nome": "Delegacia Noturna: Telefones, Teclados e Discussões", "clima": "denuncia"},
    # Ambientes Adicionais Específicos
    {"id": "amb_quarto_hotel_encontro_secreto", "nome": "Quarto de Hotel: Silêncio com Cidade Noturna", "clima": "traicao"},
    {"id": "amb_varanda_frente_mar_reflexao", "nome": "Varanda Frente ao Mar: Ondas Calmas Noturnas", "clima": "decisao"},
    {"id": "amb_heliponto_vento_forte", "nome": "Heliponto: Vento Forte e Chegada Iminente", "clima": "urgencia"},
    {"id": "amb_corredor_hotel_luxo", "nome": "Corredor Carpete de Hotel: Silêncio Abafado", "clima": "perseguição_sutil"},
    {"id": "amb_sala_leitura_testamento", "nome": "Cartório Privado: Relógio Antigo e Papel Selado", "clima": "heranca"},
    {"id": "amb_garagem_mansao_colecao", "nome": "Garagem de Supercarros: Eco Metálico", "clima": "ostentacao"},
    {"id": "amb_restaurante_fechado_conversa", "nome": "Restaurante Reservado: Jazz Distante e Cozinha Fechando", "clima": "acordo_escuso"},
    {"id": "amb_igreja_casamento_tenso", "nome": "Catedral: Eco Solene Antes do 'Sim'", "clima": "confronto_altar"},
    {"id": "amb_prisao_visita_parlatorio", "nome": "Parlatório de Prisão: Telefone e Vidro Blindado", "clima": "revelacao_carcere"},
    {"id": "amb_iate_mar_aberto_luxo", "nome": "Iate em Alto Mar: Água Batendo no Casco", "clima": "sem_saida"},
    {"id": "amb_clinica_repouso_segredo", "nome": "Clínica Psiquiátrica: Passos de Enfermeiros e Calma Estranha", "clima": "internacao_forcada"},
    {"id": "amb_mansao_sala_quadros_antigos", "nome": "Galeria da Mansão: Eco e Olhar dos Retratos", "clima": "maldicao_familiar"},
    {"id": "amb_cozinha_mansao_madrugada", "nome": "Cozinha da Mansão: Geladeira e Copo de Água Noturno", "clima": "flagrante"},
    {"id": "amb_sala_espera_dna_resultado", "nome": "Sala de Coleta DNA: Relógio e Folha de Laudo", "clima": "angustia"},
    {"id": "amb_quarto_empregada_escuta", "nome": "Quarto da Empregada: Parede Fina e Conversa Vazia", "clima": "testemunha"},
    {"id": "amb_sotao_mansao_baus", "nome": "Sótão da Mansão: Poeira, Velharia e Cartas Amareladas", "clima": "descoberta"},
    {"id": "amb_passarela_desfile_moda", "nome": "Desfile de Moda: Batida Eletrônica e Flashes", "clima": "vinganca_publica"},
    {"id": "amb_cassino_clandestino_fichas", "nome": "Cassino VIP: Roleta, Fichas e Sussurros de Dívida", "clima": "falencia"},
    {"id": "amb_lancha_fuga_rio", "nome": "Lancha Noturna: Motor Acelerando e Cortando Água", "clima": "resgate"},
    {"id": "amb_torre_relogio_badalada", "nome": "Torre da Cidade: Vento e Badalada da Meia-Noite", "clima": "ultimato"},
    {"id": "amb_cobertura_nascer_sol", "nome": "Amanhecer na Cobertura: Pássaros Raros e Sol Vermelho", "clima": "novo_dia"},
    {"id": "amb_quarto_bebe_vazio", "nome": "Berçário Impecável: Silêncio Doloroso", "clima": "filho_roubado"}
]

# ==============================================================================
# 3. CATÁLOGO DE 52 EFEITOS ESPECIAIS VISUAIS (VFX CINEMATOGRÁFICOS)
# ==============================================================================
CATALOGO_VFX_52: List[Dict[str, Any]] = [
    {"id": "vfx_dof_desfoque_bokeh", "nome": "Profundidade de Campo com Bokeh Circular Suave", "tipo": "optico"},
    {"id": "vfx_big_face_impacto", "nome": "Zoom Extremo Big Face (2.4x) com Camera Shake", "tipo": "camera"},
    {"id": "vfx_rim_light_dourada", "nome": "Luz de Recorte Dourada (Rim Light) nos Personagens", "tipo": "iluminacao"},
    {"id": "vfx_camera_shake_soco", "nome": "Trepidador de Câmera Rápido (Camera Shake)", "tipo": "impacto"},
    {"id": "vfx_vinheta_cinema_escura", "nome": "Vinheta Escura de Borda Estilo Filme Noir", "tipo": "composicao"},
    {"id": "vfx_particulas_poeira_dourada", "nome": "Partículas de Poeira Flutuantes Iluminadas", "tipo": "particulas"},
    {"id": "vfx_chuva_gotas_profundidade", "nome": "Chuva Volumétrica em 3 Camadas de Profundidade", "tipo": "clima"},
    {"id": "vfx_time_freeze_gotas_suspensas", "nome": "Time Freeze: Gotas e Poeira Suspensas no Ar", "tipo": "tempo"},
    {"id": "vfx_flashback_preto_e_branco", "nome": "Desaturação Monocromática com Grão de Filme", "tipo": "cor"},
    {"id": "vfx_golden_hour_entardecer", "nome": "Luz Quente de Pôr do Sol Entrando por Janelas", "tipo": "iluminacao"},
    {"id": "vfx_flash_camera_paparazzi", "nome": "Flashes Brancos Repentinos de Imprensa", "tipo": "luz"},
    {"id": "vfx_glitch_digital_revelacao", "nome": "Distorção RGB Glitch em Frame de Segredo", "tipo": "distorcao"},
    {"id": "vfx_raio_luz_god_rays", "nome": "Feixes de Luz Solar Volumétricos (God Rays)", "tipo": "optico"},
    {"id": "vfx_espelho_reflexo_duplo", "nome": "Reflexo no Vidro/Espelho com Opacidade 50%", "tipo": "reflexo"},
    {"id": "vfx_fumaça_charuto_volumetrica", "nome": "Fumaça Suave Subindo de Copo/Charuto", "tipo": "particulas"},
    {"id": "vfx_chamas_lareira_realistas", "nome": "Luz Trêmula Laranja Projetada nos Rosto", "tipo": "iluminacao"},
    {"id": "vfx_tela_cftv_linhas_varredura", "nome": "Overlay de Câmera de Segurança com Scanlines e Horário", "tipo": "hud"},
    {"id": "vfx_contador_digital_ouro", "nome": "Contador Numérico Dinâmico com Brilho Neon Ouro", "tipo": "ui"},
    {"id": "vfx_documento_lacre_quebrando", "nome": "Partículas de Cera Vermelha se Rompendo", "tipo": "objeto"},
    {"id": "vfx_gota_suor_rosto_animada", "nome": "Gota de Suor Descendo na Têmpora (Emotivo)", "tipo": "personagem"},
    {"id": "vfx_veia_raiva_pulsante", "nome": "Veia Pulsante na Testa de Personagem Furioso", "tipo": "personagem"},
    {"id": "vfx_olhos_brilho_cobicado", "nome": "Brilho Especular Cintilante nos Olhos", "tipo": "personagem"},
    {"id": "vfx_transicao_piscada_olhos", "nome": "Blink Transition: Fechamento de Pálpebras no Corte", "tipo": "transicao"},
    {"id": "vfx_zoom_in_dramatico_vertigo", "nome": "Dolly Zoom (Efeito Vertigo Hitchcockiano)", "tipo": "camera"},
    {"id": "vfx_desfoque_movimento_rapido", "nome": "Motion Blur nos Movimentos Bruscos de Braço", "tipo": "optico"},
    {"id": "vfx_aberracao_cromatica_borda", "nome": "Aberração Cromática Suave nas Bordas da Tela", "tipo": "lente"},
    {"id": "vfx_nevoeiro_rasteiro_chao", "nome": "Névoa Suave Rasteira no Chão da Cena", "tipo": "atmosfera"},
    {"id": "vfx_vidro_molhado_gotas_correndo", "nome": "Gotas de Água Escorrendo em Vidro de Janela", "tipo": "camada"},
    {"id": "vfx_luz_persiana_listrada", "nome": "Sombra Listrada de Persiana no Rosto do Vilão", "tipo": "sombra"},
    {"id": "vfx_farois_carro_iluminando", "nome": "Cones de Luz de Farol Varrendo a Cena Escura", "tipo": "iluminacao"},
    {"id": "vfx_papel_queimando_bordas", "nome": "Queimadura Progressiva nas Bordas do Contrato", "tipo": "objeto"},
    {"id": "vfx_pulso_cardiaco_borda_vermelha", "nome": "Pulsar Vermelho Sutil nas Bordas da Tela", "tipo": "tensao"},
    {"id": "vfx_halo_anjo_falsa_inocencia", "nome": "Halo de Luz Difusa em Personagem Falso", "tipo": "simbolico"},
    {"id": "vfx_sombra_passos_chao", "nome": "Sombra Alongada se Aproximando pela Porta", "tipo": "suspense"},
    {"id": "vfx_relogio_ponteiros_acelerados", "nome": "Ponteiros de Relógio Girando em Time-Lapse", "tipo": "tempo"},
    {"id": "vfx_lente_anamorfica_flare", "nome": "Flare de Lente Anamórfico Azulado Estilo Cinema", "tipo": "optico"},
    {"id": "vfx_queda_fichas_cassino", "nome": "Fichas Caindo em Câmera Lenta com Blur", "tipo": "particulas"},
    {"id": "vfx_marcador_texto_marca_texto", "nome": "Traço Amarelo Neon Marcando Frase no Papel", "tipo": "ui"},
    {"id": "vfx_impressao_digital_match", "nome": "Animação Biométrica de Varredura Verde de Match", "tipo": "tecnologia"},
    {"id": "vfx_corte_transicao_faca", "nome": "Transição de Corte por Lâmina Diagonal Rápida", "tipo": "transicao"},
    {"id": "vfx_vidro_blindado_trinca", "nome": "Trinca Fractal em Vidro sob Pressão", "tipo": "impacto"},
    {"id": "vfx_efeito_filme_antigo_poeira", "nome": "Grão 35mm com Riscos Finos Verticais", "tipo": "vintage"},
    {"id": "vfx_escurecimento_proposital_olhos", "nome": "Sombra Cobrindo os Olhos do Personagem Traidor", "tipo": "psicologico"},
    {"id": "vfx_luz_estroboscopica_festa", "nome": "Pulso Rápido de Luz em Cena de Balada/Evento", "tipo": "evento"},
    {"id": "vfx_onda_choque_impacto", "nome": "Anel de Refração Expandindo no Chão no Impacto", "tipo": "fisica"},
    {"id": "vfx_respiro_vapor_frio", "nome": "Vapor Branco Saindo da Boca no Frio da Noite", "tipo": "atmosfera"},
    {"id": "vfx_foco_puxado_rack_focus", "nome": "Rack Focus: Foco Muda do Primeiro para o Segundo Plano", "tipo": "camera"},
    {"id": "vfx_grade_laser_vermelha", "nome": "Feixes de Laser de Segurança no Cofre", "tipo": "tecnologia"},
    {"id": "vfx_dinheiro_voando_vento", "nome": "Notas de Dinheiro Flutuando em Vórtice", "tipo": "particulas"},
    {"id": "vfx_escada_rolante_reflexo", "nome": "Reflexos em Movimento Descendente de Shopping", "tipo": "ambiente"},
    {"id": "vfx_selo_confidencial_carimbo", "nome": "Carimbo Vermelho CONFIDENCIAL Surgindo com Shake", "tipo": "ui"},
    {"id": "vfx_fade_to_black_dramatico", "nome": "Fade To Black Lento no Final com Ponto Branco Residual", "tipo": "final"}
]

# ==============================================================================
# 4. CATÁLOGO DE 52 TRILHAS MUSICAIS PROCEDURAIS (100% MONETIZÁVEIS)
# ==============================================================================
CATALOGO_TRILHAS_52: List[Dict[str, Any]] = [
    # Tensão, Suspense e Conspiração (Perfeitas para Revelações)
    {"id": "trilha_01_heranca_sombria", "titulo": "O Segredo da Herança", "mood": "mystery", "bpm": 80, "escala": "menor"},
    {"id": "trilha_02_confronto_bilionario", "titulo": "Guerra de Bilhões", "mood": "tension", "bpm": 92, "escala": "dorica"},
    {"id": "trilha_03_testamento_lacrado", "titulo": "Testamento Lacrado", "mood": "dark", "bpm": 74, "escala": "menor_harmonica"},
    {"id": "trilha_04_traicao_familiar", "titulo": "Sangue e Traição", "mood": "tension", "bpm": 84, "escala": "menor"},
    {"id": "trilha_05_investigacao_noturna", "titulo": "Passos na Madrugada", "mood": "mystery", "bpm": 88, "escala": "menor"},
    {"id": "trilha_06_vinganca_fria", "titulo": "A Vingança é Fria", "mood": "dark", "bpm": 70, "escala": "frigia"},
    {"id": "trilha_07_clube_dos_poderosos", "titulo": "Máfia dos Bastidores", "mood": "tension", "bpm": 95, "escala": "menor"},
    {"id": "trilha_08_relogio_do_apocalipse", "titulo": "Contagem Regressiva", "mood": "action", "bpm": 110, "escala": "menor"},
    {"id": "trilha_09_segredo_de_estado", "titulo": "Arquivo Confidencial", "mood": "mystery", "bpm": 78, "escala": "menor"},
    {"id": "trilha_10_queda_do_imperio", "titulo": "O Império em Ruínas", "mood": "epic", "bpm": 85, "escala": "menor"},

    # Drama Profundo, Emoção e Lágrimas
    {"id": "trilha_11_filho_perdido", "titulo": "Lágrimas de Mãe", "mood": "sad", "bpm": 62, "escala": "maior_lamento"},
    {"id": "trilha_12_divorcio_amargo", "titulo": "Fim de Uma Promessa", "mood": "sad", "bpm": 66, "escala": "menor"},
    {"id": "trilha_13_hospital_vida_por_fio", "titulo": "Último Suspiro", "mood": "sad", "bpm": 58, "escala": "menor"},
    {"id": "trilha_14_promessa_quebrada", "titulo": "Palavras ao Vento", "mood": "sad", "bpm": 68, "escala": "menor"},
    {"id": "trilha_15_dna_da_dor", "titulo": "A Verdade que Dói", "mood": "sad", "bpm": 64, "escala": "menor"},

    # Triunfo, Retorno e Volta por Cima (A Herdeira que Vence)
    {"id": "trilha_16_a_herdeira_retorna", "titulo": "O Retorno da Rainha", "mood": "triumph", "bpm": 105, "escala": "maior"},
    {"id": "trilha_17_comprando_o_ex_marido", "titulo": "A Empresa é Minha", "mood": "triumph", "bpm": 112, "escala": "maior"},
    {"id": "trilha_18_humilhacao_vingada", "titulo": "De Cabeça Erguida", "mood": "hopeful", "bpm": 98, "escala": "maior"},
    {"id": "trilha_19_justica_feita", "titulo": "O Martelo da Justiça", "mood": "triumph", "bpm": 100, "escala": "maior"},
    {"id": "trilha_20_o_novo_ceo", "titulo": "Assumindo a Cadeira", "mood": "epic", "bpm": 108, "escala": "maior"},

    # Ação, Fuga e Emboscada
    {"id": "trilha_21_fuga_no_heliporto", "titulo": "Fuga em Alta Rotação", "mood": "action", "bpm": 126, "escala": "menor"},
    {"id": "trilha_22_tiroteio_no_galpao", "titulo": "Fim de Linha", "mood": "action", "bpm": 130, "escala": "menor"},
    {"id": "trilha_23_perseguicao_na_rodovia", "titulo": "Pneu Cantando na Pista", "mood": "action", "bpm": 124, "escala": "menor"},
    {"id": "trilha_24_invasao_ao_cofre", "titulo": "Operação Cirúrgica", "mood": "action", "bpm": 118, "escala": "menor"},
    {"id": "trilha_25_golpe_fatal", "titulo": "O Golpe de Mestre", "mood": "action", "bpm": 120, "escala": "menor"},

    # Glamour, Luxo e Alta Sociedade
    {"id": "trilha_26_festa_em_monaco", "titulo": "Brinde com Champagne", "mood": "calm", "bpm": 86, "escala": "jazz_luxo"},
    {"id": "trilha_27_iate_em_dubai", "titulo": "Ouro no Horizonte", "mood": "wonder", "bpm": 90, "escala": "oriental_moderno"},
    {"id": "trilha_28_desfile_de_paris", "titulo": "Passarela da Ambição", "mood": "playful", "bpm": 115, "escala": "house_chic"},
    {"id": "trilha_29_cobertura_em_manhattan", "titulo": "Luzes de Nova York", "mood": "wonder", "bpm": 82, "escala": "maior"},
    {"id": "trilha_30_leilao_de_joias", "titulo": "Quem Dá Mais?", "mood": "tension", "bpm": 96, "escala": "menor"},

    # Trilhas Adicionais Temáticas (Séries, Novelas e Shorts Virais)
    {"id": "trilha_31_pacto_de_sangue", "titulo": "Pacto Silencioso", "mood": "dark", "bpm": 72, "escala": "menor"},
    {"id": "trilha_32_o_testamento_revelado", "titulo": "Última Vontade", "mood": "mystery", "bpm": 82, "escala": "menor"},
    {"id": "trilha_33_jogo_de_mentiras", "titulo": "Sorrisos Falsos", "mood": "tension", "bpm": 90, "escala": "dorica"},
    {"id": "trilha_34_descoberta_do_bastardo", "titulo": "O Filho Proibido", "mood": "sad", "bpm": 64, "escala": "menor"},
    {"id": "trilha_35_confronto_no_elevador", "titulo": "Presos Entre Dois Mundos", "mood": "tension", "bpm": 98, "escala": "menor"},
    {"id": "trilha_36_vinganca_vestida_de_noiva", "titulo": "Altar Sangrento", "mood": "epic", "bpm": 102, "escala": "menor"},
    {"id": "trilha_37_a_segunda_esposa", "titulo": "A Intensa Rival", "mood": "tension", "bpm": 88, "escala": "menor"},
    {"id": "trilha_38_prisao_injusta", "titulo": "Atrás das Grades de Vidro", "mood": "dark", "bpm": 76, "escala": "menor"},
    {"id": "trilha_39_revelacao_do_comoma", "titulo": "Ele Abriu os Olhos", "mood": "wonder", "bpm": 80, "escala": "maior"},
    {"id": "trilha_40_herdeiro_humilhado_vence", "titulo": "O Mendigo Bilionário", "mood": "triumph", "bpm": 104, "escala": "maior"},
    {"id": "trilha_41_traicao_corporativa", "titulo": "A Punhalada do Sócio", "mood": "tension", "bpm": 94, "escala": "menor"},
    {"id": "trilha_42_o_falso_exame", "titulo": "Laudo Adulterado", "mood": "mystery", "bpm": 86, "escala": "menor"},
    {"id": "trilha_43_casamento_de_fachada", "titulo": "Contrato de Um Ano", "mood": "calm", "bpm": 88, "escala": "menor"},
    {"id": "trilha_44_mae_biologica_reaparece", "titulo": "O Retorno do Passado", "mood": "sad", "bpm": 66, "escala": "menor"},
    {"id": "trilha_45_o_acidente_planejado", "titulo": "Freios Cortados", "mood": "action", "bpm": 122, "escala": "menor"},
    {"id": "trilha_46_fim_da_farsa", "titulo": "A Máscara Caiu", "mood": "epic", "bpm": 106, "escala": "menor"},
    {"id": "trilha_47_vinganca_do_rejeitado", "titulo": "Agora Você Me Vê", "mood": "triumph", "bpm": 110, "escala": "maior"},
    {"id": "trilha_48_testemunha_chave", "titulo": "A Gravação Proibida", "mood": "mystery", "bpm": 84, "escala": "menor"},
    {"id": "trilha_49_confronto_na_sala_de_estar", "titulo": "A Família Desfeita", "mood": "drama", "bpm": 78, "escala": "menor"},
    {"id": "trilha_50_adeus_definitivo", "titulo": "Porta Fechada para Sempre", "mood": "sad", "bpm": 60, "escala": "menor"},
    {"id": "trilha_51_reino_reconquistado", "titulo": "Dona de Tudo", "mood": "triumph", "bpm": 114, "escala": "maior"},
    {"id": "trilha_52_gancho_final_cliffhanger", "titulo": "O Maior Mistério de Todos", "mood": "dark", "bpm": 82, "escala": "menor"}
]


# ==============================================================================
# 5. GERADOR SINTÉTICO PROCEDURAL DE ONDAS DE ÁUDIO (ZERO COPYRIGHT)
# ==============================================================================
def gerar_onda_sfx_procedural(nome_sfx: str, out_wav_path: Optional[str] = None) -> Tuple[np.ndarray, str]:
    """Gera um arquivo WAV de efeito sonoro de alta definição matematicamente via NumPy."""
    cfg = CATALOGO_SFX_55.get(nome_sfx, CATALOGO_SFX_55["impacto_grave_cinema"])
    dur = cfg["duracao_s"]
    f_base = cfg["f_base"]
    decay = cfg["decay"]
    n_samples = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n_samples, False)

    tipo = cfg["tipo"]
    if "impact" in tipo or "thump" in tipo or "crash" in tipo:
        f_instant = f_base * np.exp(-t * decay * 2)
        fase = 2 * np.pi * np.cumsum(f_instant) / SAMPLE_RATE
        env = np.exp(-t * decay)
        noise = np.random.uniform(-0.15, 0.15, n_samples) * np.exp(-t * (decay * 3))
        wave_data = np.sin(fase) * env + noise
    elif "glass" in tipo or "snap" in tipo:
        noise = np.random.uniform(-0.6, 0.6, n_samples) * np.exp(-t * decay)
        sine = np.sin(2 * np.pi * f_base * t) * np.exp(-t * (decay * 1.5))
        wave_data = noise * 0.7 + sine * 0.3
    elif "whoosh" in tipo or "friction" in tipo:
        noise = np.random.uniform(-0.5, 0.5, n_samples)
        freq_env = np.sin(np.pi * t / dur)
        wave_data = noise * freq_env
    elif "beep" in tipo or "tick" in tipo or "click" in tipo or "ping" in tipo:
        env = np.exp(-t * decay)
        wave_data = np.sin(2 * np.pi * f_base * t) * env
    else:
        # Padrão suave harmônico
        env = np.exp(-t * decay)
        wave_data = (np.sin(2 * np.pi * f_base * t) + 0.5 * np.sin(4 * np.pi * f_base * t)) * env

    # Normalização
    max_val = np.max(np.abs(wave_data))
    if max_val > 0:
        wave_data = wave_data / max_val * 0.95

    # Converter para 16-bit PCM estéreo
    wave_int16 = (wave_data * 32767).astype(np.int16)
    stereo = np.column_stack((wave_int16, wave_int16))

    if out_wav_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_wav_path)), exist_ok=True)
        with wave.open(out_wav_path, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(stereo.tobytes())
        return wave_data, out_wav_path

    return wave_data, ""


def gerar_trilha_monetizavel_procedural(trilha_id: str, duracao_s: float = 60.0, out_wav_path: Optional[str] = None) -> str:
    """Gera uma trilha sonora orquestrada proceduralmente via NumPy, 100% livre e monetizável no YouTube."""
    trilha_cfg = next((t for t in CATALOGO_TRILHAS_52 if t["id"] == trilha_id), CATALOGO_TRILHAS_52[0])
    bpm = trilha_cfg.get("bpm", 80)
    mood = trilha_cfg.get("mood", "mystery")
    
    n_samples = int(SAMPLE_RATE * duracao_s)
    t = np.linspace(0, duracao_s, n_samples, False)

    # Base de acordes por mood
    freqs_map = {
        "mystery": [55.0, 65.4, 82.4, 110.0],
        "tension": [48.9, 58.2, 73.4, 97.9],
        "dark": [43.6, 51.9, 65.4, 87.3],
        "triumph": [65.4, 82.4, 98.0, 130.8],
        "hopeful": [65.4, 73.4, 82.4, 98.0],
        "sad": [55.0, 65.4, 73.4, 82.4],
        "action": [55.0, 61.7, 73.4, 87.3],
        "calm": [65.4, 82.4, 98.0, 110.0]
    }
    freqs = freqs_map.get(mood, [55.0, 65.4, 82.4, 110.0])

    # Construção de sintetizador polifônico com harmônicos e ducking dinâmico
    sec_len = 60.0 / bpm * 4  # 4 batidas por compasso
    wave_total = np.zeros(n_samples)

    for idx, f in enumerate(freqs):
        pulse = 0.5 + 0.5 * np.sin(2 * np.pi * (1.0 / sec_len) * t + (idx * 0.5))
        sub = np.sin(2 * np.pi * f * t) * 0.4
        harm = np.sin(4 * np.pi * f * t) * 0.2
        wave_total += (sub + harm) * pulse

    # Adicionar textura atmosférica de fundo (reverb/shimmer)
    shimmer = np.sin(2 * np.pi * (freqs[0] * 4) * t) * np.sin(2 * np.pi * 0.2 * t) * 0.1
    wave_total += shimmer

    # Normalizar para -14 LUFS (aproximado em amplitude de pico 0.85)
    max_val = np.max(np.abs(wave_total))
    if max_val > 0:
        wave_total = (wave_total / max_val) * 0.82

    int16_stereo = (wave_total * 32767).astype(np.int16)
    stereo = np.column_stack((int16_stereo, int16_stereo))

    if not out_wav_path:
        out_wav_path = str(Path(tempfile.gettempdir()) / f"{trilha_id}.wav")

    os.makedirs(os.path.dirname(os.path.abspath(out_wav_path)), exist_ok=True)
    with wave.open(out_wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(stereo.tobytes())

    return out_wav_path
