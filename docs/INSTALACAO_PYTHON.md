# Instalação do App Python (Legado)

> ⚠️ **Deprecado:** Use a versão **Lua** (`apps/lua/ESRRollingStart`) — não requer Python, mais leve e nativo no CSP.
> Esta versão mantida para compatibilidade com CSPs antigos sem API `web.get`/`web.post`.

---

## Pré-requisitos
- Assetto Corsa + Content Manager
- CSP com suporte a apps Python (embutido no AC)
- Python 3.8+ (já incluso no CSP)

---

## Passo a Passo

### 1. Limpeza
Feche AC e CM. Remova pastas antigas:
```
❌ apps/python/ESRRaceControl
❌ apps/python/ESRRollingStart (versão antiga)
❌ apps/lua/ESR* (se tiver Lua antigo)
```

### 2. Copiar App
Copie `apps/python/ESRRollingStart` para:
```
assettocorsa/apps/python/ESRRollingStart/
```

### 3. Configurar `settings.ini`
Edite `apps/python/ESRRollingStart/settings.ini`:

```ini
[NETWORK]
mode = online
url = https://esr-race-control.SUA_CONTA.workers.dev
# Ou para servidor local:
# url = http://IP_DO_SERVIDOR:8765
```

**Pilotos:** `admin_token = ` (vazio)
**Admin:** Preencha `admin_token` com o mesmo do `server_config.json`

### 4. Certificados SSL (já incluso)
O arquivo `cacert.pem` (CA bundle do certifi) já está na pasta. O app Python usa para validar HTTPS.

### 5. Ativar no Content Manager
1. CM → Apps → procure **ESRRollingStart**
2. Ative
3. Se erro SSL: verifique se `cacert.pem` está na pasta do app

---

## Diferenças para App Lua

| Aspecto | Python (Legado) | Lua (Recomendado) |
|---------|-----------------|-------------------|
| Dependências | Python + certifi | Nenhuma (CSP nativo) |
| HTTPS | Via `requests` + `cacert.pem` | Via `web.get`/`web.post` nativo |
| Performance | Menor | Maior |
| Manutenção | Modo legado | Ativa |

---

## Troubleshooting

| Erro | Solução |
|------|---------|
| `SSL certificate verify failed` | `cacert.pem` faltando ou corrompido. Re-copie a pasta. |
| `ModuleNotFoundError` | CSP Python não tem módulo. Use app Lua. |
| App não carrega | Verifique `py_log.txt` na pasta do app. |
| "SEM CONEXÃO" | URL errada, firewall, ou Worker down. Teste `/state` no navegador. |

---

## Logs
```
apps/python/ESRRollingStart/py_log.txt
```