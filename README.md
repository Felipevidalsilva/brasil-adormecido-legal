# Histórias Proibidas do Brasil (blog do Brasil Adormecido)

Site: https://felipevidalsilva.github.io/brasil-adormecido-legal/
(As páginas privacidade.html e termos.html do app do YouTube continuam no mesmo endereço.)

## Como funciona
- `conteudo/historias/*.md`: histórias aprovadas. Cada uma tem data/hora de publicação; o robô só mostra quando a hora chega.
- `conteudo/rascunhos/semana-NN/`: histórias escritas esperando aprovação.
- Texto antes de `===CONTINUA===` é o gancho aberto. O resto só abre quando a pessoa entra no Clube (e-mail e/ou WhatsApp).
- Todo visitante informa a idade; menores de 18 são bloqueados.
- Estrelas de 1 a 5 no fim de cada história (média aparece a partir de 3 votos).
- `site_config.json`: nome, link da planilha (`endpoint_planilha`), redes sociais.
- `planilha/`: backend grátis no Google Apps Script. Veja `planilha/COMO_LIGAR_A_PLANILHA.md`.

## Robô (GitHub Actions, aba Actions > "Blog: publicar")
- Roda todo dia 12:05 (história do dia) e 19:20/20:20/21:20 (vídeo longo novo), horário de Brasília, e a cada mudança.
- Lê o feed público de vídeos longos do canal @brasiladormecido. Vídeo novo que bate com o `video_titulo` de uma história: o player entra nela. Vídeo novo sem história: vira post automático com título e descrição.
- **Aprovar uma semana pelo navegador:** Actions > "Blog: publicar" > Run workflow > `aprovar_semana` = 2 > Run.

## Segurança
- Site 100% estático (GitHub Pages, HTTPS): não tem servidor, banco de dados nem login para invadir.
- Content-Security-Policy: o navegador só executa scripts do próprio site e só conversa com a planilha do Google e o player do YouTube.
- Backend (Apps Script) só aceita cadastros e notas validados, com armadilha anti-robô, limite de envios e proteção contra fórmulas; não existe rota para ler os contatos.
- O final das histórias não fica em texto aberto na página (vem codificado e só é montado depois do cadastro). Não é cofre: quem souber programar consegue ler; o objetivo é captar contatos, não esconder segredo.
- Ative verificação em duas etapas no GitHub e no Google.

## Comandos (opcional, quem tiver Python)
    python3 gerador/build.py            # gera _site/
    python3 gerador/build.py --previa   # gera mostrando tudo, inclusive rascunhos (não publicar)
    python3 gerador/aprovar_semana.py 2
