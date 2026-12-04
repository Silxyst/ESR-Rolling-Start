# ESR Rolling Start

Sistema de controle de largada rolante (rolling start) para Assetto Corsa com Content Manager e CSP. Suporta duas implementações: **Lua nativa** (recomendada, sem dependências) e **Python** (legado).

---

## 🎯 Visão Geral

O **ESR Rolling Start** gerencia formações de largada para múltiplas categorias (ex: HYPERCAR, LMGT3) em corridas de endurance. O administrador controla a prova via painel web/Worker Cloudflare; os pilotos recebem indicações visuais no HUD (fila única/dupla, distância ao carro à frente, limite 80 km/h, bandeira verde).

### Arquitetura

```
┌─────────────────────────────────────────────────────────────┐
│                    CLOUDFLARE WORKER + D1                   │
│  Estado da corrida (categorias, grid, carros, revisão)      │
│  Endpoint: https://esr-race-control.<subdomain>.workers.dev │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTPS (JSON)
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│  App Lua      │  │  App Python   │  │  Race Control │
│  (Piloto)     │  │  (Piloto)     │  │  (Admin)      │
│  apps/lua/    │  │  apps/python/ │  │  server/      │
└───────────────┘  └───────────────┘  └───────────────┘
```

---

## 📦 Estrutura do Projeto

```
ESR-Rolling-Start/
├── apps/
│   ├── lua/
│   │   └── ESRRollingStart/          # ✅ RECOMENDADO - Lua nativo CSP
│   │       ├── ESRRollingStart.lua   # App principal (piloto)
│   │       └── manifest.ini          # Metadados do app CSP
│   │
│   └── python/
│       └── ESRRollingStart/          # ⚠️ LEGADO - Requer Python no AC
│           ├── ESRRollingStart.py    # Entry point AC
│           ├── esr_core.py           # Lógica principal HUD/rede
│           ├── esr_network.py        # Cliente HTTPS (certifi incluso)
│           ├── esr_formation.py      # Cálculo de ordem de formação
│           ├── formation.py          # Utilitários de formação
│           ├── network.py            # Rede (versão antiga)
│           ├── settings.ini          # Configuração (URL + token)
│           ├── cacert.pem            # CA bundle (certifi)
│           └── LICENSE-certifi.txt   # Licença do certifi
│
├── server/
│   ├── control_server.py             # Servidor local (alternativa ao Worker)
│   └── server_config.json            # Config: token, categorias, drivers, grid
│
├── cloudflare/                       # (Não incluso - deploy manual)
│   ├── worker.js                     # Código do Cloudflare Worker
│   └── schema.sql                    # Schema D1 (categorias, drivers, models, grid, state)
│
├── docs/
│   ├── INSTALACAO_LUA.md             # Guia instalação app Lua
│   ├── INSTALACAO_PYTHON.md          # Guia instalação app Python
│   ├── CONFIGURACAO_WORKER.md        # Deploy Cloudflare Worker + D1
│   ├── CONFIGURACAO_SERVIDOR_LOCAL.md# Servidor Python local
│   └── COMANDOS_ADMIN.md             # Referência API / comandos
│
├── CHANGELOG.md                      # Histórico de versões
├── LICENSE                           # Licença MIT
├── .gitignore
└── README.md                         # Este arquivo
```

---

## ✅ Requisitos

| Componente | Versão Mínima | Notas |
|------------|---------------|-------|
| **Assetto Corsa** | 1.16+ | Steam |
| **Content Manager** | Atual | Para gerenciar apps |
| **CSP (Custom Shaders Patch)** | 0.1.79+ | Apps Lua requerem CSP com `web.get`/`web.post` e JSON |
| **Python (apenas app Python)** | 3.8+ | Embutido no AC via CSP |

> **Recomendação:** Use a versão **Lua** (`apps/lua/ESRRollingStart`). Não requer Python, túnel, servidor local nem Cloudflared. Funciona direto com o Worker Cloudflare.

---

## 🚀 Instalação Rápida (App Lua - Recomendado)

### 1. Preparar o Worker Cloudflare (uma vez)

> Veja [`docs/CONFIGURACAO_WORKER.md`](docs/CONFIGURACAO_WORKER.md) para detalhes completos.

Resumo:
1. Crie banco D1 `esr-race-control-db` no Cloudflare
2. Execute `cloudflare/schema.sql` no console D1
3. Crie Worker `esr-race-control`, cole `cloudflare/worker.js`, publique
4. Em **Settings → Bindings**: adicione D1 Database `DB` → `esr-race-control-db`
5. Em **Settings → Variables and Secrets**: crie `ADMIN_TOKEN` (secret, ≥24 chars)
6. Anote a URL `https://esr-race-control.<sua-conta>.workers.dev`

### 2. Instalar o App no Assetto Corsa

```bash
# 1. Feche Assetto Corsa e Content Manager
# 2. Remova versões antigas se existirem:
#    - apps/python/ESRRaceControl
#    - apps/python/ESRRollingStart
#    - apps/lua/ESR* (qualquer pasta ESR antiga)

# 3. Copie a pasta apps/ para a raiz do Assetto Corsa
#    (apps/lua/ESRRollingStart vai para .../assettocorsa/apps/lua/ESRRollingStart)

# 4. Abra o jogo → Content Manager → Apps → ative "ESR Rolling Start"
#    (Apps Lua devem estar habilitados no CSP/CM)
```

### 3. Configurar URL do Worker

Edite `apps/lua/ESRRollingStart/ESRRollingStart.lua`, linha 2:
```lua
local URL = 'https://esr-race-control.SUA_CONTA.workers.dev'
```

> **Pilotos:** Não precisam de token nem configuração extra. Apenas a URL correta no código.

### 4. Configurar o Race Control (Admin)

Edite `server/server_config.json`:
```json
{
  "admin_token": "SEU_TOKEN_ADMIN_AQUI",
  "categories": ["HYPERCAR", "LMGT3"],
  "drivers": {
    "NomeDoPiloto": "HYPERCAR"
  },
  "car_models": {
    "ferrari_499p": "HYPERCAR",
    "porsche_963": "HYPERCAR",
    "ferrari_296_gt3": "LMGT3"
  },
  "grid": {}
}
```

---

## 🎮 Uso Durante a Corrida

### Painel do Administrador (Race Control)

Acesse `https://SEU_WORKER_URL/admin` (ou use o servidor local `python server/control_server.py`).

**Comandos disponíveis por categoria (ou `ALL`):**

| Ação | Descrição |
|------|-----------|
| `formation` | Inicia formação (fila única/dupla), ativa limite 80 km/h |
| `limit_on` / `limit_off` | Liga/desliga limite 80 km/h manualmente |
| `green` | Bandeira verde — libera a categoria (só se em formação) |
| `abort` | Aborta formação (apenas categorias não liberadas) |
| `reset` | Reseta categoria para `idle` (antes de nova corrida) |

**Fluxo típico:**
1. `formation` (todas ou por categoria) → pilotos alinham
2. `green` (por categoria) → bandeira verde, HUD pisca 3s e some
3. Após corrida: `reset` (todas) → preparar próxima prova

### HUD do Piloto

| Fase | Indicação |
|------|-----------|
| **Aguardando** | "AGUARDANDO DIREÇÃO \| Categoria" |
| **Formação (fila única)** | "MANTENHA A FILA ÚNICA" + radar distância |
| **Formação (fila dupla)** | "MANTENHA A FILA ESQUERDA/DIREITA" + radar |
| **Abortado** | "LARGADA ABORTADA - NÃO ACELERE" (vermelho) |
| **Verde** | "BANDEIRA VERDE — ACELERE!" (pisca 3s) |
| **Limite 80** | Velocidade atual + "LIMITE 80 km/h" (vermelho se >80) |

**Radar:** Mostra posição relativa ao carro alvo (à frente/atrás), distância em metros, alinhamento lateral. Cores: 🔴 <7m | 🟢 10-14m (ideal) | 🟡 fora da faixa.

---

## 🔧 Configuração Avançada

### Categorias Personalizadas

Edite `server/server_config.json`:
```json
{
  "categories": ["PRO", "AM", "GT3", "GT4"],
  "drivers": { "PilotoX": "PRO" },
  "car_models": { "bmw_m4_gt3": "GT3" }
}
```
> Atualize também o `schema.sql` e `worker.js` se mudar nomes das categorias.

### Grid Oficial (Opcional)

Preencha `grid` no `server_config.json` ou via API:
```json
"grid": {
  "HYPERCAR": [["driver1", "driver2"], ["driver3"]],  // fila dupla: array de lanes
  "LMGT3": [["driverA", "driverB", "driverC"]]        // fila única: array simples
}
```

### Importar Cadastro Antigo

Se migrou do servidor Python local:
```bash
cd cloudflare
python exportar_cadastro.py ../server/server_config.json
# Execute o SQL gerado (importar_cadastro.sql) no console D1
```

---

## 📡 API Reference (Worker / Servidor Local)

Base URL: `https://SEU_WORKER.workers.dev` ou `http://127.0.0.1:8765`

| Método | Endpoint | Auth | Descrição |
|--------|----------|------|-----------|
| `GET` | `/state` | Não | Estado completo da corrida (categorias, drivers, models, grid, revision) |
| `GET` | `/admin/check` | Bearer token | Verifica se token admin é válido |
| `POST` | `/admin/command` | Bearer token | Envia comando: `{ "category": "HYPERCAR", "action": "formation" }` |

**Exemplo curl:**
```bash
curl -H "Authorization: Bearer SEU_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"category":"ALL","action":"formation"}' \
     https://esr-race-control.SUA_CONTA.workers.dev/admin/command
```

---

## 🐛 Troubleshooting

| Problema | Solução |
|----------|---------|
| App não aparece no CM | Verifique se `apps/lua/ESRRollingStart` está na raiz do AC. Ative "Lua apps" no CSP. |
| "SEM CONEXÃO" no HUD | Confira URL no `ESRRollingStart.lua`. Teste `/state` no navegador. Verifique logs CSP (`Documentos/Assetto Corsa/logs/`). |
| Erro 403 no admin | Token incorreto no `server_config.json` ou `ADMIN_TOKEN` no Worker. |
| Grid não importa | Grid automático não implementado. Preencha manualmente no `server_config.json` ou via API. |
| Python SSL error (app Python) | `cacert.pem` incluso. Verifique se `settings.ini` aponta para ele. |
| Worker não responde | Verifique cotas Cloudflare (plano grátis: 100k req/dia). 40 pilotos × 10 min ≈ 24k req. |

**Logs úteis:**
- CSP Lua: `Documentos/Assetto Corsa/logs/` → arquivos `*Lua*` ou `*CSP*`
- Python: `py_log.txt` na pasta do app
- Worker: Cloudflare Dashboard → Workers → Logs

---

## 📄 Versões

| Versão | Data | Destaques |
|--------|------|-----------|
| **v0.7.0** (Lua) | 2026 | Transporte HTTPS nativo CSP, sem Python, radar melhorado, fila dupla |
| **v0.6.0** (Python) | 2026 | Cloudflare Worker + D1, HUD Python, certifi bundle |
| **v0.5.2** | 2026 | HUD oculta após verde, protocolo v052 |

Veja [`CHANGELOG.md`](CHANGELOG.md) para histórico completo.

---

## 🤝 Contribuição

Projeto privado para uso da liga ESR. Sugestões/relatos para o mantenedor.

---

## 📜 Licença

MIT License - veja [`LICENSE`](LICENSE).

---

## 🙋 Suporte

Para dúvidas, envie:
- Captura de tela do erro
- Logs CSP (`Documentos/Assetto Corsa/logs/`)
- JSON `/state` (sem chaves privadas)
- Versão do CSP/Content Manager