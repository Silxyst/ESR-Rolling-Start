# Changelog

Todas as mudanças notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),
e este projeto adere ao [Semantic Versioning](https://semver.org/lang/pt-BR/).

---

## [0.7.0] - 2026-12-03 - Lua Native

### Adicionado
- **App Lua nativo** (`apps/lua/ESRRollingStart/`) — transporte HTTPS direto via CSP (`web.get`/`web.post` + `JSON`)
- Eliminação de dependências Python, Cloudflared, túnel, servidor local
- Radar de formação com distância relativa, alinhamento lateral, cores dinâmicas (vermelho/amarelo/verde)
- Suporte a **fila dupla** (esquerda/direita) e fila única
- Travamento de alvo por `formation_id` (não muda durante formação)
- HUD: fase `idle`, `formation`, `aborted`, `green` (pisca 3s), limite 80 km/h
- Detecção automática de categoria via `drivers` (nome) + `car_models` (model_id)
- Fallback de ordem: grid oficial → posição de corrida → spline position
- Polling adaptativo: 1s (formação/abort/limite), 2s (idle), 5s (green/liberado)

### Alterado
- Protocolo de comunicação: revisão global (`revision`) + `formation_id` por categoria
- Worker Cloudflare mantido compatível (mesmo endpoint `/state`, `/admin/*`)

### Removido
- Necessidade de Python no Assetto Corsa
- Necessidade de `cacert.pem`, `certifi`, `settings.ini` para pilotos

---

## [0.6.0] - 2026 - Cloudflare Workers + D1

### Adicionado
- **Cloudflare Worker** (`cloudflare/worker.js`) — backend serverless
- **Banco D1** (`cloudflare/schema.sql`) — persistência de estado, drivers, models, grid
- Deploy gratuito, sem servidor próprio, HTTPS nativo
- `control_server.py` mantido como alternativa local
- Script `exportar_cadastro.py` para migração de servidor Python antigo

### Alterado
- Apps (Lua/Python) agora consomem `/state` do Worker
- Admin autentica via `ADMIN_TOKEN` (Secret no Worker) + header `Bearer`
- Polling otimizado para cotas Cloudflare (~24k req/40 pilotos/10min)

### Corrigido
- HUD oculta após bandeira verde (3s) — reduz distração
- Comunicação local versionada (`v052`) — apps piloto + admin sincronizados

---

## [0.5.2] - 2026

### Adicionado
- HUD mantém luzes por 3s após verde, depois reduz janela a 1x1 e oculta elementos
- Janela permanece registrada para reaparecer na próxima formação

### Corrigido
- Protocolo local `v052` — ambos apps usam mesmo identificador

---

## [0.5.0] - 2026

### Adicionado
- Servidor de controle Python local (`control_server.py`)
- API REST: `/state`, `/admin/check`, `/admin/command`
- Categorias configuráveis, drivers, car_models, grid
- Ações: `formation`, `limit_on/off`, `green`, `abort`, `reset`
- App Python HUD com radar, distância, limite 80 km/h

---

## [0.4.0] - 2026

### Adicionado
- Primeira versão funcional com formação por spline
- Comunicação HTTP simples
- HUD básico em Python

---

## Versões Anteriores (v0.1 - v0.3)

Desenvolvimento interno, protótipos de formação e rede.

---

## Legenda

- **Adicionado** — novas funcionalidades
- **Alterado** — mudanças em funcionalidades existentes
- **Removido** — funcionalidades removidas
- **Corrigido** — correções de bugs
- **Segurança** — correções de vulnerabilidades