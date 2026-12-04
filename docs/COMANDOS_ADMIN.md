# Referência de Comandos Administrativos

## Endpoints

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/state` | Estado público (pilotos e admin) |
| `GET` | `/admin/check` | Verifica validade do token admin |
| `POST` | `/admin/command` | Envia comando de controle |

**Autenticação:** Header `Authorization: Bearer <admin_token>`

---

## Estados de Categoria

| Fase | Descrição | Limite 80 | Próximas Ações Válidas |
|------|-----------|-----------|------------------------|
| `idle` | Aguardando direção | Não | `formation`, `reset` |
| `formation` | Formação ativa (fila única/dupla) | **Sim** | `limit_on`, `limit_off`, `green`, `abort`, `reset` |
| `aborted` | Largada abortada | **Sim** | `formation`, `reset` |
| `green` | Bandeira verde - liberada | Não | `reset` (após corrida) |

---

## Ações (POST /admin/command)

```json
{ "category": "HYPERCAR", "action": "formation" }
```

| Ação | Categorias Válidas | Efeito |
|------|-------------------|--------|
| `formation` | Uma ou `ALL` | Inicia formação, define `formation_id`, ativa `limit=true`, fase=`formation` |
| `limit_on` | Uma ou `ALL` | Ativa limite 80 km/h (fase não muda) |
| `limit_off` | Uma ou `ALL` | Desativa limite 80 km/h |
| `green` | Uma ou `ALL` | **Requer fase=formation**. Libera categoria: fase=`green`, `limit=false`, HUD pisca 3s |
| `abort` | Uma ou `ALL` | Aborta **apenas categorias não liberadas** (fase≠green). Fase=`aborted`, `limit=true` |
| `reset` | Uma ou `ALL` | Reseta para `idle`, `limit=false`, novo `formation_id` |

---

## Exemplos cURL

### Iniciar formação (todas categorias)
```bash
curl -X POST "https://SEU_WORKER/admin/command" \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"category": "ALL", "action": "formation"}'
```

### Bandeira verde apenas HYPERCAR
```bash
curl -X POST "https://SEU_WORKER/admin/command" \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"category": "HYPERCAR", "action": "green"}'
```

### Abortar LMGT3 (ainda não liberou)
```bash
curl -X POST "https://SEU_WORKER/admin/command" \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"category": "LMGT3", "action": "abort"}'
```

### Reset geral (nova corrida)
```bash
curl -X POST "https://SEU_WORKER/admin/command" \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"category": "ALL", "action": "reset"}'
```

### Consultar estado
```bash
curl "https://SEU_WORKER/state"
```

### Verificar token
```bash
curl -H "Authorization: Bearer SEU_TOKEN" "https://SEU_WORKER/admin/check"
# {"authorized": true}
```

---

## Fluxo Típico de Corrida

```
1. PRÉ-CORRIDA
   └─ reset ALL          # Limpa estado anterior

2. FORMAÇÃO
   ├─ formation ALL      # Todas categorias formam
   ├─ limit_on/off       # Ajuste fino do limite 80 (opcional)
   ├─ abort CAT          # Se alguém largou errado (só não-liberadas)
   └─ green CAT          # Libera categoria por categoria

3. CORRIDA EM ANDAMENTO
   └─ (apps mostram verde 3s, depois HUD some)

4. PÓS-CORRIDA / NOVA CORRIDA
   └─ reset ALL          # Volta tudo para idle
```

---

## Regras Importantes

1. **`green` só funciona se fase = `formation`**
   - Erro: `"Start or restart formation before green"`

2. **`abort` NÃO cancela categoria já `green`**
   - Protege contra abortar quem já largou

3. **`formation` reinicia `formation_id`**
   - Usado pelo app para travar alvo da formação (não muda durante formação)

4. **`revision` incrementa a cada comando**
   - Apps usam para detectar mudanças (polling)

5. **`ALL` aplica a todas categorias configuradas**
   - Útil para `formation ALL`, `reset ALL`

---

## Respostas de Erro Comuns

| HTTP | Erro | Causa |
|------|------|-------|
| 400 | `Unknown category` | Categoria não existe no `server_config.json` |
| 400 | `Unknown action` | Ação digitada errado |
| 400 | `Start or restart formation before green` | Tentou `green` sem `formation` antes |
| 403 | `Unauthorized` | Token errado ou header faltando |
| 404 | `Not found` | Endpoint errado |

---

## Estrutura `/state` (Resposta)

```json
{
  "revision": 42,
  "categories": {
    "HYPERCAR": {
      "phase": "formation",
      "limit": true,
      "revision": 42,
      "formation_id": 42,
      "layout": "double"
    },
    "LMGT3": {
      "phase": "idle",
      "limit": false,
      "revision": 42,
      "formation_id": 0,
      "layout": "single"
    }
  },
  "drivers": { "PilotoX": "HYPERCAR" },
  "car_models": { "ferrari_499p": "HYPERCAR" },
  "grid": {
    "HYPERCAR": [["PilotoX", "PilotoY"], ["PilotoZ"]]
  }
}
```

- `layout`: `"single"` ou `"double"` (definido no Worker/formação)
- `formation_id`: ID da formação atual (trava alvo no app Lua)
- `drivers`/`car_models`/`grid`: do `server_config.json` (Worker) ou config local