# Tech no Radar Studio

App local para criar e organizar vídeos de afiliado.

## Como abrir (Windows 11)

1. Extraia o zip, por exemplo em `C:\Projetos\tech-no-radar`.
2. Dê dois cliques em `iniciar.bat`. A primeira vez instala as dependências.
3. O app abre em http://localhost:8501. Para fechar, feche a janela preta.

Tema: menu **⋮** (canto superior direito) > **System**, **Light** ou **Dark**.

## Testes (opcional, no PowerShell, dentro da pasta)

    .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .venv\Scripts\python.exe -m pytest

## Pastas

- `app/` telas e navegação
- `core/` banco de dados e regras
- `data/` seus dados. **Não apague nem substitua ao atualizar.**
- `output/` vídeos gerados

## Fases

- [x] 1. Fundação e dashboard
- [x] 2. Produtos e coleções
- [x] 3. Projetos e roteiros
- [x] 4. Vídeos (visual, dinâmico, templates e lote)
- [x] 5. Biblioteca, calendário, resultados e backups
- [ ] 6. Testes finais e documentação

## Backups

O app copia o banco uma vez por dia, ao abrir, para `data/backups` (guarda os 10 últimos).
A tela Backups cria cópias manuais e restaura. A cópia é só do banco: para guardar também
fotos, músicas e gravações, copie a pasta `data` inteira.

## Vozes

Piper (biblioteca GPL-3.0) com as vozes pt-BR faber, cadu e jeff (CC0).
Cada voz é baixada uma vez para `data/voices`.
