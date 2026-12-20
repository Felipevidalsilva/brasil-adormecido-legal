# Como ligar a planilha de contatos (5 minutos, só pelo navegador, grátis)

Sem este passo o site funciona, mas os e-mails e WhatsApps NÃO ficam guardados. Faça uma vez só.

1. Abra **https://sheets.new** (logado na sua conta Google). Dê o nome "Clube Histórias Proibidas".
2. No menu da planilha: **Extensões > Apps Script**.
3. Apague tudo o que aparecer no editor e cole o código deste arquivo:
   https://github.com/Felipevidalsilva/brasil-adormecido-legal/blob/main/planilha/Codigo.gs
   (no GitHub, botão "Copy raw file"). Clique no disquete para salvar.
4. Na barra de cima, escolha a função **preparar** e clique em **Executar**.
   O Google vai pedir autorização: escolha sua conta > "Avançado" > "Acessar projeto (não seguro)" > Permitir.
   (Aparece "não seguro" porque o script é seu e não passou por revisão do Google. Ele só mexe nesta planilha.)
   Volte na planilha: devem aparecer as abas **Contatos** e **Notas**.
5. Clique em **Implantar > Nova implantação**. Na engrenagem, escolha **App da Web**.
   - Executar como: **Eu**
   - Quem pode acessar: **Qualquer pessoa**
   Clique em Implantar e copie o link que termina em **/exec**.
6. Mande esse link para o Claude no projeto. (Ou, no GitHub, edite `site_config.json`, cole o link em
   `"endpoint_planilha"` e salve: o robô publica sozinho em 1 minuto.)

## Por que é seguro
- "Qualquer pessoa" quer dizer que qualquer visitante pode **enviar** um cadastro ou uma nota. Ninguém consegue **ler** a lista: o código não tem nenhuma função que devolva contatos. A única coisa pública é a média de estrelas.
- A planilha continua **privada** (não compartilhe o link dela com ninguém).
- O código recusa robôs (campo armadilha e tempo mínimo), limita envios por aparelho e por minuto, rejeita textos grandes e impede que alguém injete fórmulas na planilha.
- Ative a **verificação em duas etapas** no Google (myaccount.google.com/security) e no GitHub (github.com/settings/security). Essa é a proteção mais importante de todas.

## Se mudar o código depois
Implantar > Gerenciar implantações > lápis > Versão: "Nova versão" > Implantar. O link /exec continua o mesmo.
