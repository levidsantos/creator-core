# CreatorCore

App local para criar e organizar vídeos curtos de produtos (afiliados ou não) para redes sociais.
Roda no seu computador, é gratuito e não usa APIs pagas. **A publicação é sempre manual.**

## Instalação (Windows 11)

1. Instale o Python 3.11 ou mais novo (python.org), marcando **Add python.exe to PATH**.
2. Extraia o projeto, por exemplo em `C:\Projetos\creator-core`.
3. Dê dois cliques em `iniciar.bat`. A primeira vez precisa de internet para instalar.
4. O app abre em http://localhost:8501. Para fechar, feche a janela preta.

Depois de instalado funciona sem internet (as vozes Piper são baixadas uma vez, cada uma).

## Uso, do começo ao fim

1. **Produtos:** cadastre nome, características, link de afiliado e até 3 fotos (PNG, JPG ou WEBP).
   Também dá para importar e exportar CSV.
2. **Coleções** (opcional): agrupe produtos que você usa juntos.
3. **Projetos:** crie o projeto, escolha os produtos e a ordem.
4. **Roteiro:** gere, confira e edite. Ele só repete o que está no cadastro.
5. **Vídeo:** escolha o estilo, a narração, a música e a aparência. Use **Ver prévia** antes de gerar.
   Ajustes que você quer reaproveitar podem ser salvos como template.
6. **Lote:** para gerar vários projetos em fila. Fechar o app esvazia a fila.
7. **Biblioteca:** aprove, recuse, arquive ou exclua vídeos.
8. **Calendário:** planeje a data, publique na rede social e marque como publicado.
9. **Resultados:** digite os números da rede social e do programa de afiliados e compare formatos e estilos.

Os arquivos de cada vídeo ficam em `output/ano/projeto/`: `video.mp4`, `roteiro.txt`,
`legenda.txt` e `thumbnail.png`.

Tema: menu **⋮** (canto superior direito) > **System**, **Light** ou **Dark**.

## Antes de publicar

- Confira preços e características: o cadastro pode estar desatualizado.
- Use apenas fotos e músicas que você tem autorização para usar.
- Se houver link de afiliado ou parceria paga, mantenha o aviso, e verifique as regras atuais
  da rede social e do programa de afiliados.

## Backups

O app copia o banco uma vez por dia, ao abrir, para `data/backups` (guarda os 10 últimos).
A tela **Backups** cria cópias manuais e restaura. A cópia é só do banco: para guardar também
fotos, músicas, gravações e vídeos, copie as pastas `data` e `output`.

## Atualizar

Pare o app (`Ctrl+C`), substitua os arquivos e rode `iniciar.bat`.
**Não apague nem substitua as pastas `data` e `output`.**

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| `python` não é reconhecido | Reinstale o Python marcando **Add python.exe to PATH**. |
| Falha ao instalar dependências | Confira a internet e rode `iniciar.bat` de novo. Se persistir, apague a pasta `.venv`. |
| O app abre em 8502 em vez de 8501 | Já há outra janela do app aberta. Feche a que não estiver usando. |
| Voz do Windows não encontrada | Configurações > Hora e idioma > Fala > Adicionar vozes > Português (Brasil). |
| Não consigo excluir um vídeo | Feche o player ou a pasta que está usando o arquivo. |
| Banco de dados não abre | Guarde uma cópia de `data/database.db` e substitua por um arquivo de `data/backups`, renomeado para `database.db`. |

## Desenvolvimento

    .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .venv\Scripts\python.exe -m pytest

- `app/` telas e navegação
- `core/` banco de dados e regras
- `tests/` testes automáticos (usam um banco temporário, nunca os seus dados)

## Componentes de terceiros

- Fontes JetBrains Mono, Inter e Space Grotesk (SIL OFL; licenças em `core/fonts`).
- Piper (GPL-3.0) e vozes pt-BR faber, cadu e jeff (CC0).
- Streamlit, Pillow e FFmpeg (via imageio-ffmpeg).
