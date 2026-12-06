# Instalar com o Claude Code (prompt pronto)

Abra o **Claude Code** na pasta do repositório (`C:\jarvis-imobi`) e cole o prompt abaixo. Ele confere o PC,
mostra o plano, pede o seu "sim" e instala tudo em ordem, testando cada parte. Logins e senhas continuam sendo seus.

```powershell
cd C:\jarvis-imobi
claude
```

---

```text
Você vai instalar a infraestrutura completa do Jarvis Imobi neste PC Windows, a partir deste repositório.
Leia antes: README.md, instalar.ps1, docs/ARQUITETURA.md e docs/SEGURANCA.md.

Regras:
- Nunca leia, crie com conteúdo, nem mostre arquivos .env de senha ou chave. Nunca digite senha, código de
  verificação ou chave de API: quando precisar de login (Claude Code, GitHub, Docker), abra a tela e peça para eu fazer.
- Baixe só de fontes oficiais (winget, GitHub dos projetos, PyPI, npm, Docker Hub) e avise o tamanho antes.
- Não use modo "aceitar tudo". Antes de instalar, me mostre o plano e espere o meu "sim".
- Comandos que levam mais de 2 minutos: rode em segundo plano e acompanhe.

Passos:
1. Rode .\instalar.ps1 -Verificar e me resuma: o que já existe, o que falta, espaço em disco e memória.
2. Pergunte a pasta do projeto (padrão C:\imobi), o nome da empresa, como devo ser chamado, a cidade
   (descubra latitude e longitude) e a frase de ativação.
3. Com o meu "sim", rode .\instalar.ps1 -PastaProjeto '<pasta>' e acompanhe cada etapa. Se uma etapa falhar,
   diagnostique, corrija e rode de novo só o que falta (o instalador pula o que já existe).
4. Preencha C:\jarvis\voz\config.local.env com as respostas do passo 2 (JARVIS_EMPRESA, JARVIS_DONO,
   JARVIS_CIDADE, JARVIS_LAT, JARVIS_LON, JARVIS_SENHA). Pergunte quais sistemas quero na tela (JARVIS_SISTEMAS).
5. Peça para eu rodar "claude auth login" e confirmar.
6. Crie a estrutura do escritório em <pasta>\escritorio com uma sala de exemplo (pasta com CLAUDE.md
   descrevendo a missão), para o Habblaud e a tela mostrarem algo.
7. Teste e me mostre o resultado de cada um:
   - .\instalar.ps1 -Conferir: jarvis-hud, habblaud e codegraph "healthy" (o codegraph leva alguns minutos),
     tela respondendo em :8765 e navegador do Jarvis (Chrome) no ar em :9333
   - http://localhost:8765 abre a tela; http://localhost:4747 abre o Habblaud
   - abra a tela também pelo celular ou numa janela estreita e confira que as peças viram uma coluna
   - C:\jarvis\jarvis-voz.cmd --sem-musica abre o Jarvis; na barra da tela digite "que horas são?"
   - no painel Navegador: aparece "AO VIVO"; clique na página e digite uma busca (acentos chegam na hora);
     ＋ abre uma aba e × fecha; 🔑 Login mostra a janela real do Chrome (clique de novo para esconder).
     Se eu quiser entrar em algum sistema, peça para EU fazer o login nessa janela.
   - Get-ScheduledTask JarvisShow e JarvisNavegador existem (iniciar-tudo.ps1 e voz\navegador-sempre.ps1)
8. No fim, diga em poucas linhas o que ficou pronto, o que não foi testado e como desfazer
   (seção "Desinstalar" de docs/ARQUITETURA.md).
```
