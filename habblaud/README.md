# Habblaud (escritório virtual)

O Habblaud é um projeto aberto (licença MIT) de [marmottajr/habblaud](https://github.com/marmottajr/habblaud):
cada pasta com uma sessão do Claude Code vira uma sala, com os agentes trabalhando ao vivo.

Aqui fica só o **patch** do Jarvis Imobi sobre a versão 1.0.3 (commit `faa1a01`), aplicado pelo `instalar.ps1`:

- Salas mostram a equipe cadastrada na pasta (`.claude/agents` e skills), mesmo com o Habblaud no Docker
  (`HABBLAUD_PROJECT_MAP` traduz a pasta do Windows para a pasta montada no container).
- Salas fixas (`HABBLAUD_FIXED_ROOMS`): aparecem mesmo sem sessão aberta.
- Pasta dos projetos montada somente leitura (`HABBLAUD_PROJECTS_HOST`).
- Healthcheck tolerante a picos (várias sessões abrindo ao mesmo tempo).

Aplicar à mão:

```powershell
git clone https://github.com/marmottajr/habblaud.git C:\habblaud
cd C:\habblaud
git checkout -B imobi faa1a01
git apply C:\jarvis-imobi\habblaud\habblaud-imobi.patch
Copy-Item C:\jarvis-imobi\habblaud\.env.exemplo .env    # troque __PASTA_PROJETO__ pela sua pasta
npm ci
npm run docker:up                                        # http://localhost:4747
```

Gerar o patch de novo depois de mudar o Habblaud: `git diff faa1a01 --output=habblaud-imobi.patch -- . ':!scripts/vazio'`.
