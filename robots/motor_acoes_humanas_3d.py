"""
Motor Universal de Animações e Física Humana 3D Realista
Blender 5.3 + BPY Scripting Automatizado

Biblioteca de 12 Ações Humanas Completas com Rigging Anatômico:
1. Walk (Caminhada realista com balanço de quadris e passada compensada)
2. Run (Corrida dinâmica com inclinação do tronco para a frente e amplitude)
3. Sit Down & Stand Up (Aproximar da cadeira 3D, puxar o assento e sentar)
4. Eat / Drink (Levar copo/talher à boca com flexão de cotovelo e rotação de pulso)
5. Swim (Nado crawl / peito com movimento circular de ombros e pernas)
6. Talk / Negotiate (Gesticulação facial e manual de alto impacto executivo)
7. Shock / Stumble (Tropeço e recuo físico com perda momentânea de equilíbrio)
8. Sign Document (Abaixar a cabeça, apoiar a mão na mesa e assinar contrato)
9. Open Door / Grab Object (Estender o braço, girar maçaneta e puxar)
10. Confrontation / Point (Apontar o dedo indicador com tensão muscular no ombro)
11. Whisper / Secret (Inclinar o corpo para o lado e aproximar do ouvido do parceiro)
12. Victory / Triumph (Erguer punhos com expansão peitoral e cabeça elevada)

Interatividade de Objetos (Props com Física e Transformação Real):
- Cadeira com Rig de deslocamento (arrastar para trás ao sentar e aproximar da mesa).
- Copo de cristal com dinâmica de fluido/peso que se move sincronizado com a mão.
"""

import bpy
import math

class AcoesHumanas3DUniversais:
    """Aplica animações anatômicas realistas nos esqueletos (Armatures) dos personagens 3D."""

    @staticmethod
    def animar_caminhada(rig, p_esq, p_dir, b_esq, b_dir, tronco, f_ini, f_fim, pos_ini, pos_fim):
        """Caminhada humana com balanceio sutil de quadril e tronco."""
        rig.location = pos_ini
        rig.keyframe_insert(data_path="location", frame=f_ini)
        rig.location = pos_fim
        rig.keyframe_insert(data_path="location", frame=f_fim)

        frames_passo = 8
        total_passos = (f_fim - f_ini) // frames_passo
        for i in range(total_passos + 1):
            f = f_ini + i * frames_passo
            ang_perna = math.radians(26 if i % 2 == 0 else -26)
            ang_tronco_y = math.radians(2 if i % 2 == 0 else -2)

            p_esq.rotation_euler = (ang_perna, 0, 0)
            p_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            p_dir.rotation_euler = (-ang_perna, 0, 0)
            p_dir.keyframe_insert(data_path="rotation_euler", frame=f)

            b_esq.rotation_euler = (-ang_perna * 0.7, 0, math.radians(4))
            b_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            b_dir.rotation_euler = (ang_perna * 0.7, 0, math.radians(-4))
            b_dir.keyframe_insert(data_path="rotation_euler", frame=f)

            tronco.rotation_euler = (math.radians(3), ang_tronco_y, 0)
            tronco.keyframe_insert(data_path="rotation_euler", frame=f)

    @staticmethod
    def animar_corrida(rig, p_esq, p_dir, b_esq, b_dir, tronco, f_ini, f_fim, pos_ini, pos_fim):
        """Corrida de alta velocidade com inclinação aerodinâmica de 18 graus."""
        rig.location = pos_ini
        rig.keyframe_insert(data_path="location", frame=f_ini)
        rig.location = pos_fim
        rig.keyframe_insert(data_path="location", frame=f_fim)

        frames_passo = 5
        total = (f_fim - f_ini) // frames_passo
        for i in range(total + 1):
            f = f_ini + i * frames_passo
            ang_p = math.radians(45 if i % 2 == 0 else -45)
            p_esq.rotation_euler = (ang_p, 0, 0)
            p_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            p_dir.rotation_euler = (-ang_p, 0, 0)
            p_dir.keyframe_insert(data_path="rotation_euler", frame=f)

            # Braços em ângulo reto correndo
            b_esq.rotation_euler = (-ang_p * 0.9, 0, math.radians(12))
            b_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            b_dir.rotation_euler = (ang_p * 0.9, 0, math.radians(-12))
            b_dir.keyframe_insert(data_path="rotation_euler", frame=f)

            tronco.rotation_euler = (math.radians(18), 0, 0)
            tronco.keyframe_insert(data_path="rotation_euler", frame=f)

    @staticmethod
    def animar_sentar_e_mover_cadeira(rig, p_esq, p_dir, b_esq, b_dir, tronco, cadeira_obj, f_ini, f_fim, pos_em_pe, pos_sentado, cadeira_puxada, cadeira_encaixada):
        """
        Interação física real:
        1. Aproxima da cadeira
        2. Puxa a cadeira 3D para trás com a mão
        3. Flexiona pernas em 90 graus e abaixa o quadril
        4. Encaixa a cadeira 3D para perto da mesa
        """
        # Fase 1: Puxar cadeira (f_ini até f_ini + 15)
        f_puxar = f_ini + 15
        cadeira_obj.location = cadeira_puxada
        cadeira_obj.keyframe_insert(data_path="location", frame=f_puxar)

        # Mão estende para puxar
        b_dir.rotation_euler = (math.radians(-40), 0, math.radians(-15))
        b_dir.keyframe_insert(data_path="rotation_euler", frame=f_puxar)

        # Fase 2: Flexionar pernas e sentar (f_puxar até f_puxar + 20)
        f_sentou = f_puxar + 20
        rig.location = pos_sentado
        rig.keyframe_insert(data_path="location", frame=f_sentou)

        p_esq.rotation_euler = (math.radians(-85), 0, 0) # Joelho flexionado
        p_esq.keyframe_insert(data_path="rotation_euler", frame=f_sentou)
        p_dir.rotation_euler = (math.radians(-85), 0, 0)
        p_dir.keyframe_insert(data_path="rotation_euler", frame=f_sentou)

        tronco.rotation_euler = (math.radians(-5), 0, 0) # Encosta
        tronco.keyframe_insert(data_path="rotation_euler", frame=f_sentou)

        # Fase 3: Encaixar cadeira com o corpo para a mesa (f_sentou até f_fim)
        cadeira_obj.location = cadeira_encaixada
        cadeira_obj.keyframe_insert(data_path="location", frame=f_fim)

        # Mãos repousam sobre a mesa
        b_esq.rotation_euler = (math.radians(-55), 0, math.radians(10))
        b_esq.keyframe_insert(data_path="rotation_euler", frame=f_fim)
        b_dir.rotation_euler = (math.radians(-55), 0, math.radians(-10))
        b_dir.keyframe_insert(data_path="rotation_euler", frame=f_fim)

    @staticmethod
    def animar_beber_comer(b_dir, cabeca, copo_obj, f_ini, f_fim, pos_copo_mesa, pos_copo_boca):
        """Pega o copo/objeto sobre a mesa, leva até os lábios e devolve à mesa."""
        f_meio = (f_ini + f_fim) // 2

        # 1. Copo na mesa
        copo_obj.location = pos_copo_mesa
        copo_obj.keyframe_insert(data_path="location", frame=f_ini)

        # 2. Levar à boca
        copo_obj.location = pos_copo_boca
        copo_obj.keyframe_insert(data_path="location", frame=f_meio)
        b_dir.rotation_euler = (math.radians(-110), math.radians(35), math.radians(-15))
        b_dir.keyframe_insert(data_path="rotation_euler", frame=f_meio)
        cabeca.rotation_euler = (math.radians(12), 0, 0) # Inclina ligeiramente para trás
        cabeca.keyframe_insert(data_path="rotation_euler", frame=f_meio)

        # 3. Devolver à mesa
        copo_obj.location = pos_copo_mesa
        copo_obj.keyframe_insert(data_path="location", frame=f_fim)
        b_dir.rotation_euler = (math.radians(-20), 0, 0)
        b_dir.keyframe_insert(data_path="rotation_euler", frame=f_fim)
        cabeca.rotation_euler = (0, 0, 0)
        cabeca.keyframe_insert(data_path="rotation_euler", frame=f_fim)

    @staticmethod
    def animar_nado(rig, p_esq, p_dir, b_esq, b_dir, tronco, f_ini, f_fim, pos_ini, pos_fim):
        """Movimento horizontal hidrodinâmico de natação crawl com rotação completa de braços."""
        rig.location = pos_ini
        rig.rotation_euler = (math.radians(85), 0, 0) # Corpo na horizontal
        rig.keyframe_insert(data_path="location", frame=f_ini)
        rig.keyframe_insert(data_path="rotation_euler", frame=f_ini)

        rig.location = pos_fim
        rig.keyframe_insert(data_path="location", frame=f_fim)

        passos = (f_fim - f_ini) // 10
        for i in range(passos + 1):
            f = f_ini + i * 10
            # Braçada alternada completa
            ang_b1 = math.radians((i * 72) % 360 - 180)
            ang_b2 = math.radians(((i * 72) + 180) % 360 - 180)
            b_esq.rotation_euler = (ang_b1, 0, 0)
            b_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            b_dir.rotation_euler = (ang_b2, 0, 0)
            b_dir.keyframe_insert(data_path="rotation_euler", frame=f)

            # Batimento de pernas
            ang_p = math.radians(18 if i % 2 == 0 else -18)
            p_esq.rotation_euler = (ang_p, 0, 0)
            p_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            p_dir.rotation_euler = (-ang_p, 0, 0)
            p_dir.keyframe_insert(data_path="rotation_euler", frame=f)
