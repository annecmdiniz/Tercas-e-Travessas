# Perfis Ue mais leves — terças e travessas

Aplicativo Streamlit, com dois módulos no menu superior (**Terças** e **Travessas**), que escolhe o perfil U enrijecido (Ue) **mais leve** para um vão, um espaçamento e os carregamentos da planilha *Verificação de terças e travessas biapoiadas*, conforme a ABNT NBR 14762:2010.

- **Terças**: combinações da aba "Terça biapoiada"; cargas gravitacionais decompostas (cos θ / sen θ); My e Vx biapoiados no vão L.
- **Travessas**: combinações da aba "Travessa biapoiada" (1,25PP + 1,35CP com ou sem 1,4 × vento); vento em x com a travessa biapoiada no vão L;
  permanentes em y, no plano do fechamento, com viga contínua sobre os tirantes (nt+1 vãos); flechas ℓ/180 no plano (Iy) e L/120 sob vento (Ief).

## O que o app faz

- Verifica todos os perfis Ue da NBR 6355:2012 e do catálogo Metform (118 perfis), ou só um dos dois catálogos, além de um perfil personalizado opcional.
- Usa as combinações da planilha:
  - ELU: Comb1 a Comb4;
  - ELS: CombServ1 a CombServ5.
- Faz as verificações do DobraDim e do app do Lucas, usando apenas essas combinações:
  - Mx+, Mx− (FLT sob sucção) e My (Anexo E, dois sentidos);
  - Vy e Vx;
  - interações 9.8.4 (Mx–Vy e My–Vx) e 9.9;
  - flechas L/180 e L/120 com Ief pelo MLE.
- Aplica o limite de índice de aproveitamento (I.A.) escolhido pelo usuário, por exemplo 90%.
- Mostra:
  - o ranking por massa linear;
  - a memória detalhada de qualquer perfil, exportável em Word com equações editáveis;
  - o estudo paramétrico (vão, espaçamento, vento de sucção ou nº de tirantes × perfil mais leve).

## Estrutura

| Arquivo | Conteúdo |
|---|---|
| `app.py` | Interface Streamlit |
| `engine.py` | Seção, larguras efetivas (MLE), resistências da NBR 14762 |
| `fsm.py` | Método das faixas finitas (Mℓ e Mdist) |
| `calc.py` | Terças: combinações, esforços, verificações; busca (comum aos módulos) |
| `calc_trav.py` | Travessas: combinações, viga contínua sobre tirantes, verificações |
| `report_trav.py` | Memória de cálculo das travessas |
| `report.py`, `figures.py`, `export.py` | Memória de cálculo, figuras e exportação Word/Excel |
| `data/perfis.json` | Banco de perfis com Mℓ e Mdist pré-calculados |
| `precompute_fsm.py` | Recalcula `data/perfis.json` a partir de `data/perfis_raw.json` |
| `tests/test_validacao.py` | Validação contra o DobraDim e o app do Lucas |

## Rodar no seu computador

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Publicar na internet (GitHub + Streamlit Community Cloud, gratuito)

1. **Crie uma conta no GitHub** (github.com), se ainda não tiver.
2. **Crie um repositório novo**: botão *New repository*, nome por exemplo `ue-mais-leve`, visibilidade *Public* ou *Private*, e clique em *Create repository*.
3. **Envie os arquivos**:
   1. Na página do repositório, clique em *uploading an existing file*.
   2. Arraste **todo o conteúdo** desta pasta, incluindo as pastas `data`, `tests` e `.streamlit`.
   3. Clique em *Commit changes*.

   Pastas que começam com ponto (`.streamlit`) às vezes ficam ocultas no Windows. Se não aparecer, crie o arquivo pelo próprio GitHub:
   1. Clique em *Add file › Create new file*.
   2. Use o nome `.streamlit/config.toml`.
   3. Cole o conteúdo do arquivo.
4. **Entre no Streamlit Community Cloud** (share.streamlit.io) com a conta do GitHub e autorize o acesso.
5. Clique em **Create app › Deploy a public app from GitHub** e preencha:
   - Repository: `seu-usuario/ue-mais-leve`;
   - Branch: `main`;
   - Main file path: `app.py`.
6. Em *Advanced settings*, escolha Python 3.12 e clique em **Deploy**.

   A primeira instalação leva alguns minutos. O pacote `pypandoc_binary` já traz o pandoc usado na exportação para Word.
7. O app ganha um endereço do tipo `https://ue-mais-leve.streamlit.app`.
   - Se o repositório for privado, compartilhe o app em *Share* com os e-mails autorizados.
   - Quando alterar algum arquivo no GitHub, o app se atualiza sozinho.

Apps gratuitos "dormem" depois de alguns dias sem uso. Basta abrir o link e clicar em *Yes, get this app back up!*.

## Premissas principais (terças; as das travessas estão na aba Sobre e na memória)

- Barra biapoiada.
- Mesa superior travada pela telha: sem FLT sob momento positivo.
- FLT apenas sob sucção, com Lb = L/(nt+1) e Cb informado.
- Cargas gravitacionais decompostas:
  - q·cosθ gera Mx e Vy;
  - q·senθ gera My e Vx, com o vão integral L.
- MLE governa; MSE e MRD aparecem na memória apenas para comparação.
- Interação 9.8.4 com o MRd do 9.8.2.1 e soma dos máximos, como na planilha. A opção "mesma seção" está disponível.
- Não verificados:
  - esmagamento da alma (Anexo D);
  - flecha no plano da cobertura;
  - ligações e tirantes.

Resultados a serem verificados por profissional legalmente habilitado.
