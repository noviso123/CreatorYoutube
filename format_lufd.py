import json

with open('transcript_Lufd9aG1_VA.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

linhas = []
for item in data:
    s = item['start']
    m, sec = divmod(int(s), 60)
    t = item['text']
    linhas.append(f"[{m:02d}:{sec:02d}] {t}")

texto_completo = '\n'.join(linhas)
with open('transcricao_Lufd9aG1_VA.txt', 'w', encoding='utf-8') as f:
    f.write(texto_completo)

print(f"Total de segmentos formatados: {len(data)}")
print("--- Primeiros 15 segmentos ---")
print('\n'.join(linhas[:15]))
