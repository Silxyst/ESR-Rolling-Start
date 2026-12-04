# Deploy do Cloudflare Worker + D1

> **Pré-requisito:** Conta Cloudflare (gratuita). Não precisa de domínio próprio.

---

## 1. Criar Banco D1

1. Acesse [Cloudflare Dashboard](https://dash.cloudflare.com) → **Workers & Pages** → **D1**
2. **Create database** → Nome: `esr-race-control-db`
3. Anote o **Database ID** (UUID)

---

## 2. Executar Schema SQL

1. No D1, clique no banco criado → **Console**
2. Cole **todo o conteúdo** de `cloudflare/schema.sql` e execute
3. Deve criar tabelas: `categories`, `drivers`, `car_models`, `grid`, `state`

> **Schema esperado:**
> ```sql
> CREATE TABLE categories (name TEXT PRIMARY KEY, phase TEXT, limit INTEGER, revision INTEGER, formation_id INTEGER);
> CREATE TABLE drivers (name TEXT PRIMARY KEY, category TEXT);
> CREATE TABLE car_models (model TEXT PRIMARY KEY, category TEXT);
> CREATE TABLE grid (category TEXT, lane INTEGER, position INTEGER, driver TEXT, PRIMARY KEY(category, lane, position));
> CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);  -- guarda revision global
> ```

---

## 3. Criar e Configurar Worker

1. **Workers & Pages** → **Create application** → **Create Worker** → "Hello World" / "Start from scratch"
2. Nome: `esr-race-control` (ou outro)
3. **Edit code** → Substitua **todo** o código pelo conteúdo de `cloudflare/worker.js`
4. **Deploy**

---

## 4. Binding D1

No Worker → **Settings** → **Bindings** → **Add** → **D1 Database**:
- **Variable name:** `DB` (exatamente `DB`)
- **Database:** `esr-race-control-db` (selecione o criado no passo 1)
- **Save and deploy** se solicitado

---

## 5. Secret ADMIN_TOKEN

No Worker → **Settings** → **Variables and Secrets** → **Add** → **Secret**:
- **Variable name:** `ADMIN_TOKEN` (exatamente `ADMIN_TOKEN`)
- **Value:** token aleatório **≥24 caracteres** (ex: `openssl rand -hex 32`)
- **Save and deploy** se solicitado

> ⚠️ **NUNCA** compartilhe este token. Apenas o admin o usa no `server_config.json`.

---

## 6. Verificar Deploy

1. Copie a URL `workers.dev` do Worker (ex: `https://esr-race-control.usuario.workers.dev`)
2. Abra no navegador: `https://SUA_URL/state`
3. Resposta esperada (JSON):
```json
{
  "revision": 0,
  "categories": {
    "HYPERCAR": {"phase":"idle","limit":false,"revision":0,"formation_id":0},
    "LMGT3": {"phase":"idle","limit":false,"revision":0,"formation_id":0}
  },
  "drivers": {},
  "car_models": {},
  "grid": {}
}
```
4. Teste auth: `https://SUA_URL/admin/check` → deve dar 403 (sem token)
5. Com token: `curl -H "Authorization: Bearer SEU_TOKEN" https://SUA_URL/admin/check` → `{"authorized":true}`

---

## 7. Configurar Apps

### App Lua (Pilotos)
Edite `apps/lua/ESRRollingStart/ESRRollingStart.lua`:
```lua
local URL = 'https://esr-race-control.SUA_CONTA.workers.dev'
```

### Race Control (Admin) - server_config.json
```json
{
  "admin_token": "MESMO_TOKEN_DO_ADMIM_TOKEN_SECRET",
  "categories": ["HYPERCAR", "LMGT3"],
  "drivers": {},
  "car_models": {},
  "grid": {}
}
```

> **mode=online** é padrão (usa Worker). Não precisa de `control_server.py` rodando.

---

## 8. Importar Cadastro Antigo (Opcional)

Se já tinha carros cadastrados no servidor Python local:
```bash
cd cloudflare
python exportar_cadastro.py ../server/server_config.json
```
Execute o `importar_cadastro.sql` gerado no **Console D1** (após o schema).
> Só funciona em banco vazio (revision 0) para não sobrescrever corrida em andamento.

---

## Custos / Cotas (Plano Gratuito)

| Recurso | Limite Gratuito | Estimativa ESR (40 pilotos, 10 min formação) |
|---------|-----------------|-----------------------------------------------|
| Requests/dia | 100.000 | ~24.000 (poll 1s) + admin |
| CPU time | 10 ms/request | OK |
| D1 storage | 5 GB | Mínimo |
| D1 reads/dia | 5 milhões | OK |

**Monitoramento:** Dashboard → Workers → Metrics / D1 → Metrics.

---

## Atualizações Futuras

| Ação | Como fazer |
|------|------------|
| Atualizar código Worker | Edit code → colar novo `worker.js` → Deploy |
| Mudar schema D1 | Console D1 → ALTER TABLE / novo schema.sql |
| Rotacionar token | Novo secret `ADMIN_TOKEN` → atualizar `server_config.json` → Deploy |
| Adicionar categoria | Editar `categories` no `server_config.json` + `worker.js` + `schema.sql` → redeploy |

---

## Troubleshooting

| Erro | Solução |
|------|---------|
| `DB binding not found` | Binding name deve ser exatamente `DB` (maiúsculo) |
| `ADMIN_TOKEN not set` | Secret name deve ser exatamente `ADMIN_TOKEN` |
| `/state` retorna vazio/erro | Schema não executado ou binding errado |
| 403 no admin/check | Token errado ou header `Authorization: Bearer <token>` faltando |
| CORS error | Worker não tem CORS; apps fazem request same-origin via CSP (OK) |

---

## Arquivos Necessários (Não Incluídos no Repo - Deploy Manual)

```
cloudflare/
├── worker.js      # Código do Worker (JS)
├── schema.sql     # Schema D1
└── exportar_cadastro.py  # Script migração (opcional)
```

> Esses arquivos contêm segredos/lógica de deploy. Mantenha localmente, **não commite tokens**.