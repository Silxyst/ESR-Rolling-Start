# Instalação do App Lua (Recomendado)

## Pré-requisitos
- Assetto Corsa + Content Manager atualizado
- CSP 0.1.79+ com suporte a `web.get`, `web.post` e `JSON` (padrão nas versões recentes)

---

## Passo a Passo

### 1. Limpeza de versões anteriores
Feche **Assetto Corsa** e **Content Manager**. Remova pastas antigas se existirem:
```
❌ apps/python/ESRRaceControl
❌ apps/python/ESRRollingStart
❌ apps/lua/ESR*  (qualquer pasta ESR antiga em apps/lua)
```
> Não remova outros apps (ex: `apps/lua/esp`, `apps/python/other_apps`).

### 2. Copiar o App
Copie a pasta **`apps`** deste repositório para a **raiz do Assetto Corsa**:
```
📁 assettocorsa/
   └── 📁 apps/
       └── 📁 lua/
           └── 📁 ESRRollingStart/     ← Esta pasta
               ├── ESRRollingStart.lua
               └── manifest.ini
```

### 3. Configurar URL do Worker
Edite `apps/lua/ESRRollingStart/ESRRollingStart.lua`, **linha 2**:
```lua
local URL = 'https://esr-race-control.SUA_CONTA.workers.dev'
```
Substitua pela URL real do seu Worker Cloudflare (obtida no deploy).

### 4. Ativar no Content Manager
1. Abra o Content Manager
2. Vá em **Apps** → procure **ESR Rolling Start**
3. Ative a chave (toggle) ao lado
4. Se não aparecer: verifique se **Apps Lua** está habilitado nas configurações do CSP/CM

### 5. Testar Conexão
- Entre em um servidor (pode ser offline/solo)
- Abra o app ESR Rolling Start (barra lateral do CM ou tecla configurada)
- Deve mostrar: `AGUARDANDO DIREÇÃO | [Categoria]` ou `SEM CONEXÃO - AGUARDE DIREÇÃO`
- Se "SEM CONEXÃO": verifique URL, internet, e `/state` no navegador

---

## Para Pilotos (Distribuição)
Envie apenas a pasta configurada:
```
apps/lua/ESRRollingStart/  (com URL já editada no .lua)
```
**NÃO** envie o token admin, `server_config.json`, nem a pasta `server/`.

---

## Troubleshooting

| Sintoma | Causa / Solução |
|---------|-----------------|
| App não lista no CM | Pasta na localização errada. Deve ser `assettocorsa/apps/lua/ESRRollingStart/` |
| "CSP sem API web/JSON" | CSP antigo. Atualize CSP via Content Manager → Atualizações → Custom Shaders Patch |
| "SEM CONEXÃO" persistente | URL errada, Worker down, ou firewall. Teste `https://SEU_WORKER/workers.dev/state` no navegador |
| Erro Lua no log | Envie `Documentos/Assetto Corsa/logs/*Lua*` e `*CSP*` para diagnóstico |

---

## Logs Úteis
```
Documentos/Assetto Corsa/logs/
├── lua_log.txt
├── csp_log.txt
└── ...outros logs CSP
```