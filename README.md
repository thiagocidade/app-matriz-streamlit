# Matriz Orçamentária (MVP) — IFRR (PNP Microdados 2024)

Este projeto é um **MVP em Python + Streamlit** para explicar, de forma **transparente e auditável**, como chegamos aos números usados na **Matriz de Distribuição Orçamentária (Portaria MEC nº 646/2022)**, com foco em:

- **Matrículas brutas (microdados)** vs **Matrícula Total / “Aluno‑Matriz” (matrículas ajustadas)**  
- Passo a passo por **etapas** (com fórmulas e variáveis exibidas)
- Quebra por **campus (Unidade de Ensino)** e por **curso**
- Indicadores acadêmicos (taxa de evasão, eficiência acadêmica, RAP) com base nos microdados

> Importante: Os microdados incluídos neste repositório são **apenas do IFRR** (ano PNP 2024).

---

## Requisitos

- **Python 3.11 ou 3.12** (recomendado)  
  > Se você estiver usando Python 3.14, o `pandas` ainda pode não ter wheel pronta e o pip tentará compilar do fonte.

---

## Rodando do zero (Linux / Pop!_OS)

```bash
cd matriz-pnp-microdados

python -m venv .venv
source .venv/bin/activate

pip install -U pip
pip install -r requirements.txt

streamlit run app/Home.py
```

---

## Onde estão os dados?

Os CSVs de microdados vêm em `data/raw/`:

- `microdados_matriculas_2024.csv`
- `microdados_eficiencia_academica_2024.csv`
- `microdados_servidores_2024.csv`
- `microdados_financeiro2_2024.csv`

Você também pode **substituir** pelos seus arquivos (mesmo layout de colunas) dentro do app.

---

## Como o app calcula a Matrícula Total (“Aluno‑Matriz”)

O app implementa as fórmulas descritas na **Portaria MEC nº 646/2022**, no trecho do cálculo da **Matrícula Total (MT)**:

1. QTDC (duração do ciclo)
2. CHMD e CHA
3. FECH
4. DACP e FEDA (dias ativos do ciclo no período analisado)
5. FECHDA e MECHDA
6. MP (ponderação por esforço do curso)
7. BA (bonificação agro) — **configurável**
8. MT
9. Ajuste EAD (0,80 ou 0,25 conforme financiamento)

O app mostra **cada variável**, **cada fórmula** e os **agregados** por curso/campus.

---

## Ajustes necessários (Agro)

A bonificação agro (BA) depende de identificar cursos/campi “agro”.  
No MVP, isso é controlado por uma planilha simples:

`data/config/agro_override.csv`

Você pode editar pelo próprio app na página **Config**.

---

## Exportação / auditoria

Em cada página, você pode baixar o **dataframe calculado** (CSV) para auditar os números.

---

## Licença

Uso interno/educacional.
