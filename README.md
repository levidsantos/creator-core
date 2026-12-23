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
- [ ] 4. Vídeos (4A estilo visual pronto; faltam 4B narração e legendas, 4C templates e lote)
- [ ] 5. Biblioteca, calendário, resultados e backups
- [ ] 6. Testes finais e documentação
