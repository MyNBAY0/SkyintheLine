# 🏙️ Skyline — Gerenciador de mods para Cities: Skylines II no Linux
[English](README.md) | [Italiano](README.it.md) | [Español](README.es.md) | **Português** | [Deutsch](README.de.md) | [Français](README.fr.md) | [简体中文](README.zh-CN.md) | [Русский](README.ru.md)

Inspirado no **Skyve** e feito para o **Fedora** (e qualquer distro Linux): gerencia mods do
**Thunderstore/BepInEx** e playsets do **Paradox Mods** para Cities: Skylines II rodando via
**Steam + Proton**, cuidando automaticamente das armadilhas de compatibilidade do Linux.

- **Zero dependências**: apenas a biblioteca padrão do Python 3.9+ (já instalada no Fedora).
- **Interface web local**: backend + UI no navegador, sem Electron, sem serviço externo.
- **Seguro**: nunca mexe em mods instalados manualmente; backups `.bak` antes de qualquer gravação em arquivos da Steam/Paradox.

> Sem afiliação ou endosso da Colossal Order, Paradox Interactive ou Skyve.

---

## 📦 Instalação

Requisitos: Linux, Python 3.9+ e Steam com Cities: Skylines II (via Proton).

### Instalação rápida (recomendada)

```bash
curl -fsSL https://raw.githubusercontent.com/MyNBAY0/SkyintheLine/main/install.sh | bash
```

O script copia o app para `~/.local/share/skyline`, cria o comando `skyline` em
`~/.local/bin` e uma entrada no menu de aplicativos. Se `~/.local/bin` não estiver no seu `PATH`,
o script avisa.

Depois, execute:

```bash
skyline
```

### A partir de um clone local

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./install.sh
```

### Sem instalar

```bash
git clone https://github.com/MyNBAY0/SkyintheLine.git
cd SkyintheLine
./start-fedora.sh
# or: python3 skyline.py
```

Só quer testar a UI sem o CS2 instalado?

```bash
./start-fedora.sh --demo --no-browser   # demo environment: fake Steam, real BepInEx and mods
```

Opções úteis: `--port 9000`, `--game-path "/path/Cities Skylines II"`,
`--steam-root /mnt/games/Steam`, `--prefix-path /path/pfx` (para Lutris/Heroic).

### Atualizar / desinstalar

Para atualizar, execute novamente o mesmo comando de instalação (a configuração em `~/.config/skyline-mm`
não é tocada). Para desinstalar:

```bash
rm -rf ~/.local/share/skyline ~/.local/bin/skyline \
       ~/.local/share/applications/skyline.desktop \
       ~/.config/skyline-mm ~/.local/share/skyline-mm ~/.cache/skyline-mm
```

---

## ✨ Funcionalidades

| Funcionalidade | Detalhes |
|---|---|
| **Detecção automática** | Steam nativa (RPM Fusion) e **Flatpak**, várias bibliotecas via `libraryfolders.vdf`, jogo (appid 949230), prefixo Proton `compatdata/949230/pfx`, versão do Proton em `CompatToolMapping`; as opções de inicialização são lidas da instalação da Steam dona do jogo |
| **BepInEx em um clique** | Baixa o **BepInEx 5 win_x64** mais recente do GitHub e instala na pasta do jogo (o CS2 é Unity Mono: precisa do 5, NÃO do 6 IL2CPP) |
| **Correção automática do winhttp** | O detalhe crítico no Proton: sem `WINEDLLOVERRIDES="winhttp=n,b" %command%` os mods não carregam. O Skyline grava isso nas opções de inicialização (com a Steam fechada) ou permite copiar o texto |
| **Catálogo Thunderstore** | Comunidade `cities-skylines-ii` ao vivo, busca/filtros/ordenação, cache de 10 min + snapshot offline incluído |
| **Instalação com dependências** | Resolve a árvore de dependências, baixa os zips, extrai com segurança (contra path traversal), trata o `BepInExPack` |
| **Perfis estilo Skyve** | Vários perfis (Vanilla+, Modded, Test…), ativar/duplicar/excluir, aplicação sincronizada com `BepInEx/plugins` |
| **Atualizações** | Compara versões instaladas ↔ mais recentes, atualização individual ou em massa |
| **Paradox Mods** | Lê `playset_config.json` / `mod_directory.json` no prefixo, ativa playsets, liga/desliga por mod, limpeza de versões antigas, backups automáticos |
| **Diagnóstico** | 18 verificações de compatibilidade com correções automáticas + notas de Linux/Proton (ProtonDB, logs, patches do jogo…) |
| **Iniciar jogo** | `steam -applaunch 949230` (ou via Flatpak) direto da UI |

## 🔎 Preflight do CS2 e versões de mods

- **Logs e falhas**: o Diagnóstico lê apenas a cauda recente de `Player.log`, `Player-prev.log` e `Logs/*.log`, detectando loops de erros, despejos/relatórios de falhas, dependências do Paradox ausentes, versões mistas de Harmony e mods feitas para outra versão do jogo. O visualizador multilog tem filtros e busca.
- **Thunderstore**: até 40 versões por mod; em **Minhas mods** → **Versões** você pode atualizar ou voltar para uma versão anterior. O estado ativado/desativado é preservado e a versão anterior só é substituída após uma extração bem-sucedida.
- **Paradox**: o detalhe da mod mostra o histórico de versões e o changelog. Se uma versão já estiver no disco (`pdx_mods`, `mods_subscribed`, pastas `HOLD_*`) você pode restaurá-la com o jogo fechado: o Skyline faz backup das pastas atuais em `.cache/Mods/.skyline-backups/`. O launcher Paradox pode baixar novamente a versão mais recente na próxima inicialização; o Skyline nunca baixa mods do Paradox diretamente.

## 🧭 Configuração inicial recomendada

1. Na Steam: **Propriedades do CS2 → Compatibilidade → Proton Experimental** (ou um GE-Proton recente).
2. **Inicie o jogo uma vez** (cria o prefixo Proton) e abra o **Paradox Mods** no jogo (inicializa o cache local).
3. Abra o Skyline → **Diagnóstico**: clique em *Instalar BepInEx* e depois em *Configurar automaticamente* para o override do winhttp (feche a Steam antes da correção automática ou copie o texto manualmente para as opções de inicialização).
4. Vá em **Thunderstore**, instale mods, gerencie-os em **Meus mods** e **Perfis**.
5. **Inicie o jogo** pelo Skyline. Se um mod não carregar: `BepInEx/LogOutput.log` na pasta do jogo.

## 📁 Onde ficam os arquivos

| Item | Caminho (modo real) |
|---|---|
| Configuração | `~/.config/skyline-mm/config.json` |
| Perfis e mods | `~/.local/share/skyline-mm/profiles/<profile>/plugins/` |
| Cache do catálogo | `~/.cache/skyline-mm/catalog.json` |
| App instalado | `~/.local/share/skyline/` |
| Mods aplicados ao jogo | `<library>/steamapps/common/Cities Skylines II/BepInEx/plugins/` |
| Manifesto de pastas gerenciadas | `BepInEx/plugins/.skyline-managed.json` |
| Playset Paradox | `<pfx>/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods/` |

**Garantia de segurança**: aplicar um perfil remove apenas as pastas listadas no
manifesto `.skyline-managed.json`. Qualquer mod adicionado manualmente não é tocado.
Toda gravação em arquivos da Steam/Paradox cria antes um backup `.bak-<timestamp>`.

## ⚠️ Notas importantes

- **Playsets do Paradox**: são sincronizados com o servidor Paradox quando o jogo inicia; alterações
  locais do Skyline podem ser sobrescritas pela sincronização no jogo (os backups `.bak` estão lá para cobrir isso).
  O esquema JSON pode mudar com patches: se não for reconhecido, o Skyline o exibe somente leitura
  em vez de gravar às cegas.
- **Feche a Steam** ao usar a correção automática das opções de inicialização: a Steam reescreve
  `localconfig.vdf` ao sair e reverteria a mudança.
- **Após um patch do CS2** atualize os mods de código: DLLs antigas podem travar o jogo.
- Evite duplicatas do mesmo mod entre Thunderstore e Paradox Mods.

## 🗂️ Estrutura do projeto

```
SkyintheLine/
├── skyline.py              # entrypoint
├── start-fedora.sh         # quick start from source
├── install.sh              # installer (copies to ~/.local/share/skyline + `skyline` command)
├── assets/icon.svg         # icon
├── app/
│   ├── server.py           # HTTP server + JSON API (stdlib only)
│   ├── config.py           # context/config (real or demo)
│   ├── steam.py            # Steam/Proton/launch options detection
│   ├── vdf.py              # Valve KeyValues parser + surgical writes
│   ├── bepinex.py          # BepInEx install from GitHub
│   ├── thunderstore.py     # catalog, dependencies, install/update
│   ├── profiles.py         # profiles + manifest-tracked application
│   ├── paradox.py          # Paradox playsets and cache in the prefix
│   ├── diagnostics.py      # compatibility checks + fixes
│   ├── demo.py             # realistic demo environment
│   └── util.py
├── static/                 # web UI (vanilla JS, no dependencies)
├── tests/test_regressions.py  # tests (stdlib only): python3 tests/test_regressions.py
└── data/catalog_snapshot.json  # offline fallback catalog (real data)
```

## 🆕 Novidades na v0.2.0

- **Detecção correta de opções de inicialização com várias contas**: lê `userdata/<SteamID64>/config/localconfig.vdf` (a configuração por conta que realmente importa) com fallback para o `config/config.vdf` global; contas sem bloco próprio herdam o global. Corrigido o falso positivo "override winhttp AUSENTE" quando o override já estava configurado em outra conta.
- **Correção automática confiável**: cria o bloco `apps/949230` se estiver faltando, atualiza a chave existente sem tocar nos outros apps (bug: a correção sempre falhava quando a chave já existia), backup `.bak` e releitura verificada.
- **Diagnóstico winhttp**: novo resumo por origem — qual conta/arquivo tem qual valor, com um selo "usado pelo Skyline" e uma explicação do porquê.
- **Seletor de conta Steam** nas Configurações (opções de inicialização): deixe em "Automático" ou force uma conta específica.
- **Configuração da Steam isolada por instalação**: RPM e Flatpak não se contaminam; blocos WebStorage e cache de shaders com o mesmo nome não são confundidos com as configurações de inicialização do jogo.
- **UI responsiva**: layout usável a partir de 375px, alvos de toque ≥44px, foco visível, `prefers-reduced-motion` respeitado.
- Versão do app visível na UI; diagnóstico do Paradox: resumo de JSON bruto funcionando; inicialização do modo demo mais robusta.

## 🔧 Solução de problemas

| Problema | Solução |
|---|---|
| Mods não carregam | Opções de inicialização: `WINEDLLOVERRIDES="winhttp=n,b" %command%` (Diagnóstico → correção) |
| BepInEx não inicia | Precisa do **5.x win_x64**, não do 6. Reinstale pelo Diagnóstico |
| Crash após um patch do jogo | Atualize os mods (Meus mods → Atualizar todos) ou desative-os um por um |
| Jogo não inicia com Proton | Tente Proton Experimental / GE-Proton; verifique os arquivos do jogo; confira o ProtonDB |
| Log dos mods | `BepInEx/LogOutput.log` na pasta do jogo |
| Log do Proton | `PROTON_LOG=1 %command%` → `~/steam-949230.log` |
| Biblioteca em outro disco | Configurações → overrides de caminho (ou `--steam-root`) |
| Comando `skyline` não encontrado | `~/.local/bin` não está no seu PATH: use `~/.local/bin/skyline` ou adicione ao PATH |

## 🤝 Contribuindo

Use as **GitHub Issues** para relatar problemas ou sugerir funcionalidades. Traduções desta página são bem-vindas.
Rode os testes com:

```bash
python3 tests/test_regressions.py
```

---

*Skyline v0.2.0 — feito para jogar no Fedora sem brigar com o Wine. 🐧*
