# Servidor Local (Alternativa ao Cloudflare Worker)

Use esta opção se **não quiser usar Cloudflare** ou para desenvolvimento/teste offline.

> ⚠️ Requer: Python 3.8+, porta 8765 aberta no firewall, IP acessível pelos pilotos (LAN/VPN/Tailscale/ZeroTier).

---

## 1. Configurar `server/server_config.json`

```json
{
  "admin_token": "TOKEN_ADMIN_LOCAL_MIN_16_CHARS",
  "categories": ["HYPERCAR", "LMGT3"],
  "drivers": {
    "PilotoUm": "HYPERCAR",
    "PilotoDois": "LMGT3"
  },
  "car_models": {
    "ferrari_499p": "HYPERCAR",
    "porsche_963": "HYPERCAR",
    "ferrari_296_gt3": "LMGT3"
  },
  "grid": {}
}
```

- `admin_token`: mínimo 16 chars, use `openssl rand -hex 16`
- `categories`: lista de categorias (nomes livres, sem "ALL")
- `drivers`: mapeamento nome_do_piloto → categoria
- `car_models`: mapeamento model_id_do_carro → categoria
- `grid`: opcional, para grid oficial (ver abaixo)

---

## 2. Iniciar Servidor

```bash
cd server
python control_server.py
# Ou com opções:
python control_server.py --bind 0.0.0.0 --port 8765 --config server_config.json
```

Saída esperada:
```
ESR control listening on 127.0.0.1:8765
```

> Use `--bind 0.0.0.0` para aceitar conexões da rede local (não só localhost).

---

## 3. Configurar Apps para Servidor Local

### App Lua (Pilotos)
Edite `apps/lua/ESRRollingStart/ESRRollingStart.lua`:
```lua
local URL = 'http://IP_DO_SERVIDOR:8765'
```
> Use IP da máquina do servidor na rede local (ex: `192.168.1.50:8765`).
> **Não use `localhost` ou `127.0.0.1`** nos PCs dos pilotos.

### App Python (Legado)
Edite `apps/python/ESRRollingStart/settings.ini`:
```ini
[network]
url = http://IP_DO_SERVIDOR:8765
mode = online
admin_token =  (vazio para pilotos)
```

---

## 4. Testar

No navegador (qualquer PC na rede):
- `http://IP_DO_SERVIDOR:8765/state` → JSON do estado
- `http://IP_DO_SERVIDOR:8765/admin/check` → 403 (sem token)
- Com token: `curl -H "Authorization: Bearer SEU_TOKEN" http://IP:8765/admin/check`

---

## 5. Grid Oficial (Opcional)

Edite `grid` no `server_config.json`:
```json
"grid": {
  "HYPERCAR": [
    ["driver1", "driver2"],   // Lane 1 (esquerda)
    ["driver3", "driver4"]    // Lane 2 (direita)
  ],
  "LMGT3": [
    ["driverA", "driverB", "driverC"]  // Fila única = array simples
  ]
}
```
Reinicie o servidor após alterar.

---

## 6. Firewall / Rede

**Windows Defender Firewall:**
- Entrada: Porta 8765 TCP → Permitir
- Ou: `netsh advfirewall firewall add rule name="ESR Race Control" dir=in action=allow protocol=TCP localport=8765`

**Roteador (se pilotos externos):**
- Port forward 8765 → IP do servidor
- Ou use **Tailscale / ZeroTier / WireGuard** (recomendado, sem port forward)

---

## 7. Diferenças Worker vs Local

| Aspecto | Cloudflare Worker | Servidor Local |
|---------|-------------------|----------------|
| Hospedagem | Nuvem (grátis) | Seu PC |
| Disponibilidade | 99.9% | Só enquanto PC ligado |
| Acesso pilotos | HTTPS público | LAN/VPN/Tunnel |
| Persistência | D1 (SQLite cloud) | Memória (perde ao reiniciar) |
| Grid automático | Não implementado | Não implementado |
| Custo | Grátis (cotas) | Grátis |
| Setup | Único (deploy) | Cada sessão |

> **Persistência local:** O servidor Python guarda estado em memória. Se reiniciar, volta ao `idle`. Use `reset` antes de cada corrida.

---

## 8. Executar como Serviço (Windows)

Para rodar em background:

```powershell
# Criar tarefa agendada ou usar NSSM (Non-Sucking Service Manager)
# Ou simplesmente: pythonw control_server.py  (sem console)
```

---

## 9. Troubleshooting

| Problema | Solução |
|----------|---------|
| `Address already in use` | Porta 8765 ocupada. Mude `--port` ou mate processo antigo |
| Pilotos não conectam | Firewall bloqueando. Teste `telnet IP 8765` do PC do piloto |
| `admin_token` inválido | Mínimo 16 chars. Verifique `server_config.json` e header `Authorization: Bearer <token>` |
| Estado some ao reiniciar | Normal (memória). Use `reset` antes de cada corrida |
| SSL/HTTPS | Local usa HTTP. App Lua aceita HTTP. Para HTTPS local: use Cloudflared tunnel ou Caddy/ngrok |

---

## 10. Comando Rápido (Resumo)

```bash
# 1. Configurar token e categorias
nano server/server_config.json

# 2. Iniciar (bind 0.0.0.0 para rede)
python server/control_server.py --bind 0.0.0.0 --port 8765

# 3. Editar URL no app Lua
# apps/lua/ESRRollingStart/ESRRollingStart.lua → local URL = 'http://SEU_IP:8765'

# 4. Distribuir app Lua configurado aos pilotos
```