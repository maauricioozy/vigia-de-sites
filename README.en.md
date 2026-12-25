<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/cover-dark.png">
    <img src="docs/cover-light.png" alt="Vigia de Sites. Site down? You find out before your customers.">
  </picture>
</p>

A watchman that runs on your own computer, visits your pages **the way someone who clicked your ad does** and messages you when one of them goes down or breaks. It is for people who pay for Google Ads or Meta Ads and would rather not hear from the client that today's budget went to a dead page. The name means "site watchman" in Portuguese.

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0f7b6c?style=flat-square" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Windows%20%C2%B7%20Mac%20%C2%B7%20Linux-141416?style=flat-square" alt="Windows, Mac and Linux">
  <a href="https://github.com/maauricioozy/vigia-de-sites/releases/latest"><img src="https://img.shields.io/github/v/release/maauricioozy/vigia-de-sites?style=flat-square&label=version&color=0f7b6c" alt="Latest version"></a>
  <a href="https://github.com/maauricioozy/vigia-de-sites/actions/workflows/testes.yml"><img src="https://img.shields.io/github/actions/workflow/status/maauricioozy/vigia-de-sites/testes.yml?branch=main&style=flat-square&label=tests&color=0f7b6c" alt="Test status"></a>
</p>

**[Download](https://github.com/maauricioozy/vigia-de-sites/releases/latest/download/vigia-de-sites.zip)** · **[Install](#install)** · **[How to use](#how-to-use)** · **[Português](README.md)**

<p align="center">
  <img src="docs/demo.gif" alt="A page's server is taken down, the dashboard turns red with the ad budget at risk, a message reaches the phone and another one says when the page is back.">
</p>

> [!NOTE]
> The app itself is in Brazilian Portuguese only, and so are the messages it sends. This page explains every screen in English.

## What it does

### Shows how much money is at risk

You tell it the daily budget of each page. When one goes down, the dashboard and the message say how much ad money is still sending people there.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/painel-escuro.png">
  <img src="docs/telas/painel-claro.png" alt="Dashboard with one page down, the daily budget still sending people to it and the list of pages with their last 24 hours.">
</picture>

### Arrives the same way your customer does

Google and Meta add a code to the address on every click, and some pages open fine for you and fail with that code. The watchman visits as a phone and with the code. When the problem only happens there, it says so.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/clique-escuro.png">
  <img src="docs/telas/clique-claro.png" alt="A page open in the dashboard with a note saying the problem only happens to people who come from the ad.">
</picture>

### Notices a page that opens broken

Blank screen, WordPress critical error, domain for sale, hosting account suspended, redirect to some other site. The server answers that all is well, and still nobody buys there.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/quebrada-escuro.png">
  <img src="docs/telas/quebrada-claro.png" alt="On the left, the phone of someone who clicked the ad shows only the WordPress critical error. On the right, the dashboard says the page is broken, why, and the daily budget going to it.">
</picture>

### One message when it goes down, one when it is back

Before telling you, it visits the page again, so a glitch that fixes itself does not become a scare. If ten pages on the same server go down together, you get one message listing all ten.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/mensagens-escuro.png">
    <img src="docs/telas/mensagens-claro.png" width="380" alt="Two messages: the page went down, with the budget and what to do, and the page is back, with how long it was out.">
  </picture>
</p>

### Writes where you already look

Telegram, Discord, Slack, email, ntfy (a free notification app), WhatsApp through an Evolution API server of yours, or any other system through a webhook. Each page can write to a different place.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/avisos-escuro.png">
  <img src="docs/telas/avisos-claro.png" alt="The window for choosing where messages go, with the seven channels.">
</picture>

### Keeps the history and watches what is about to expire

Response time for the last 24 hours, 30 days of outages and how long each one lasted. You also hear about it before the security certificate or the domain registration expires.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/historico-escuro.png">
  <img src="docs/telas/historico-claro.png" alt="A page open in the dashboard with the response time chart, the last 30 days, the certificate and the domain registration.">
</picture>

Also included: a message when the WhatsApp link, the form, the Google tag or the Meta pixel disappears from the page, slow page alerts, light and dark themes and a demo with made-up sites.

## Install

### Windows

1. Download [vigia-de-sites.zip](https://github.com/maauricioozy/vigia-de-sites/releases/latest/download/vigia-de-sites.zip).
2. Right-click the file, choose **Properties**, tick **Unblock** and click **OK**. Windows blocks programs that come from the internet, and this is how you say you trust this one.
3. Right-click it again, choose **Extract All** and keep the folder somewhere permanent, such as Documents.
4. Open the folder and double-click **Abrir o Vigia** (open the watchman). If Python, the language the app is written in, is missing, it asks before installing it: press `S` for yes or `N` for no.

The dashboard opens in your browser. Paste the address of your first page, click **Testar** (test) and then **Vigiar esta página** (watch this page). After that, open **Avisos** (alerts), pick where the messages should go and click **Mandar um teste** (send a test).

You can close the browser: the watchman keeps working. To see the dashboard again, double-click **Abrir o Vigia**.

> [!TIP]
> Want to look around first? On the first screen, click **Veja a demonstração** (see the demo). It comes with made-up sites that you take down yourself to watch the message arrive.

> [!NOTE]
> Windows did not let it open? Step 2 was missed. Delete the extracted folder, unblock the zip and extract it again. If a blue warning shows up, click **More info** and then **Run anyway**: it appears because the file has no paid digital signature.

### Mac and Linux

With [Python](https://www.python.org/downloads/) 3.11 or newer installed, in the terminal:

```sh
git clone https://github.com/maauricioozy/vigia-de-sites
cd vigia-de-sites
python3 -m vigia
```

The dashboard opens in your browser, and from there it is the same as on Windows. Closing the terminal turns the watchman off: to keep it going, follow the next part.

### Keep it always on

The watchman only works while the computer is on. On Windows, open **Ajustes** (settings) in the dashboard and tick **Abrir junto com o Windows** (open with Windows). From then on it starts by itself, with no window.

What if the watchman itself stops? In **Ajustes**, the **Sinal de vida** (heartbeat) field calls an outside service every 5 minutes. When the signal goes missing, that service is the one that tells you. [healthchecks.io](https://healthchecks.io) does this for free: create a check with a period of 5 minutes and a grace time of 15, and paste the address it gives you into the watchman.

<details>
<summary><b>On Windows, the dashboard does not show that option</b></summary>

This happens when Python came from the Microsoft Store. You can turn it on by hand:

1. Press `Windows` + `R`, type `shell:startup` and press Enter. The folder with what starts along with Windows opens.
2. In the app's folder, right-click **Abrir o Vigia**, then **Show more options** and **Create shortcut**.
3. Drag the shortcut to the folder from step 1.
4. To start it without opening the browser, right-click the shortcut, choose **Properties** and add ` --sem-navegador` at the end of the **Target** field.
</details>

<details>
<summary><b>On a Mac, with launchd</b></summary>

If the watchman is open, turn it off in **Ajustes** (settings). In the terminal, go to its folder and paste the whole block:

```sh
mkdir -p ~/Library/LaunchAgents
cat > ~/Library/LaunchAgents/vigia-de-sites.plist <<FIM
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0">
<dict>
  <key>Label</key><string>vigia-de-sites</string>
  <key>WorkingDirectory</key><string>$PWD</string>
  <key>ProgramArguments</key>
  <array>
    <string>$(command -v python3)</string>
    <string>-m</string>
    <string>vigia</string>
    <string>--sem-navegador</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
</dict>
</plist>
FIM
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/vigia-de-sites.plist
```

The watchman's folder cannot be in Documents, Desktop or Downloads: macOS usually stops a program that starts by itself from reading those folders.

- **Update:** in the folder, `git pull` and `launchctl kickstart -k gui/$(id -u)/vigia-de-sites`.
- **Undo:** `launchctl bootout gui/$(id -u)/vigia-de-sites` and delete the `.plist` file.

These steps follow Apple's documentation, but nobody has tried them on a Mac yet. [Tell us how it went](https://github.com/maauricioozy/vigia-de-sites/issues).
</details>

<details>
<summary><b>On Linux, with systemd</b></summary>

If the watchman is open, turn it off in **Ajustes** (settings). Create the file `~/.config/systemd/user/vigia-de-sites.service` and change the folder to yours:

```ini
[Unit]
Description=Vigia de Sites

[Service]
WorkingDirectory=%h/vigia-de-sites
ExecStart=/usr/bin/python3 -m vigia --sem-navegador
Restart=on-failure

[Install]
WantedBy=default.target
```

Then, in the terminal:

```sh
systemctl --user enable --now vigia-de-sites
loginctl enable-linger
```

The second line keeps the watchman running after you log out.

- **Update:** in the folder, `git pull` and `systemctl --user restart vigia-de-sites`.
- **Undo:** `systemctl --user disable --now vigia-de-sites`.

On a server, the dashboard stays closed to the internet. To open it from your computer: `ssh -L 8765:127.0.0.1:8765 you@server` and, in the browser, http://127.0.0.1:8765.
</details>

### Update and uninstall

- **Update:** in **Ajustes**, click **Desligar o vigia** (turn the watchman off) and confirm. Download the new version, unblock it and extract it over the old folder. Your pages and history live in another folder and are left alone.
- **Uninstall:** in **Ajustes**, untick **Abrir junto com o Windows** and click **Salvar** (save). Open **Ajustes** again, click **Desligar o vigia** and confirm. Then delete the program's folder and the `.vigia-de-sites` folder, which is in your user folder.

## How to use

| You want to | Do this |
|---|---|
| Watch a page | **Adicionar página** (add page), paste the address, **Testar agora** (test now), **Vigiar esta página** |
| Add several at once | **Adicionar página**, **Colar várias de uma vez** (paste several at once), one address per line |
| See the budget at risk | Fill in the page's **Verba por dia** (daily budget) |
| Send each client's alerts to a different place | Open the page, **Editar** (edit), **Mais opções** (more options), **Avisar em** (send alerts to) |
| Be told if a text disappears, such as the price | **Mais opções**, **Texto que precisa aparecer na página** (text that must be on the page) |
| Say the page is fine the way it is | Open the page and click **É assim mesmo** (it is meant to be like this) |
| Give a page a rest | **Pausar** (pause), and later **Voltar a vigiar** (watch again) |
| Not wait for the next round | **Conferir agora** (check now) |

<details>
<summary><b>When each message goes out</b></summary>

These are the factory settings. The ones marked with * can be changed in **Ajustes**.

| What happened | When it tells you |
|---|---|
| Page down or broken | After 5 minutes* of trouble in a row and at least 3 visits |
| The page is back | After 2 good visits in a row |
| Up and down all the time | Just one message, and another when it goes 30 minutes without failing |
| Was up and down, and is now down for good | One more message, after 1 hour in which every visit failed |
| The site blocked the watchman, taking it for a bot | After 30 minutes, as **Não consigo conferir** (I can't check). Never as an outage |
| Takes more than 8 seconds* | After 3 slow visits in a row, at most once a day |
| The WhatsApp link, form, tag or pixel is gone | After 30 minutes |
| Security certificate | 14, 7, 3 and 1 day before it expires |
| Domain registration | 30, 15, 7, 3 and 1 day before it expires, and on the day |
| Your internet went down | Nothing about the sites. It waits for the connection to come back |
| The computer was off | Nothing, or a message when it is back, if you turn that on in **Ajustes** |

Visits happen every 5 minutes*. When a page fails, it comes back every minute until it is sure.
</details>

## Privacy

Your pages, the history and the passwords for the channels stay in a folder on your computer, `.vigia-de-sites`. There is no sign-up, no account and no usage statistics. The watchman only talks to these addresses:

| Who | What for | When |
|---|---|---|
| The pages you added | To make the visit. It identifies itself as Vigia de Sites, so the owner can recognize it | Every 5 minutes |
| The channels you turned on | To deliver the message | When there is something to tell |
| Connection test addresses from Google, Microsoft and Firefox | To know whether the problem is your own internet | Only when a page fails |
| IANA and the domain registry | To find out when the domain expires. They only get the domain name | Once a day. You can turn it off |
| The **Sinal de vida** (heartbeat) service | To say the watchman is alive | Only if you fill it in |

The dashboard only answers to the computer it runs on. Passwords are stored as plain text in the `config.toml` file; if you prefer, write `env:NAME` in place of the password and keep the value in an environment variable.

## Limits

- **A computer that is off does not watch.** To cover the whole night, leave it on a machine that stays on.
- **It does not build the page the way a browser does.** On a page made only with JavaScript, it checks that the files that build it exist, but it cannot see an error inside them.
- **It looks from one place only, your internet connection.** A page that fails only in another city or carrier goes unnoticed.
- **The budget is simple arithmetic:** the daily amount you typed, divided by 24 hours. It does not read your ads account and does not pause campaigns.
- **An outage shorter than 5 minutes sends no message**, unless you lower that time.
- **Some domain endings do not publish the expiry date.** In that case, the dashboard says it does not know.
- **Each channel was tested against a stand-in service**, built from the official documentation. For Discord, the documentation confirmed the message format, but not the on-screen steps. That is why the **Mandar um teste** (send a test) button exists.
- **If the computer shuts down at the exact moment of sending**, the message may arrive twice.
- **It was tested on Windows 11.** On Mac and Linux, the automated tests run on GitHub, but nobody has clicked through the app there, nor tried the automatic start.
- **It has not run for weeks on end yet.** The longest real-time test lasted 45 minutes, with 40 pages. Longer periods were simulated with a fast clock.
- **The automatic Python installation** has not been tested on a brand-new computer.
- The screens are in Brazilian Portuguese only.

## Common questions

<details>
<summary><b>Do the visits spend my ad budget or pollute my reports?</b></summary>

They do not spend it: the watchman opens the page address directly, without clicking the ad. And since it does not run JavaScript, Google Analytics and the Meta pixel do not count the visit. A counter that runs on the server, like the one in some WordPress plugins, may count it.
</details>

<details>
<summary><b>How long until the message arrives?</b></summary>

Between 5 and 11 minutes after the page goes down: up to 5 until the next visit, plus 5 to confirm. News of the recovery is quicker, 1 to 4 minutes. Many failures fix themselves in under 5 minutes, and people who get false alarms stop reading the messages. To hear sooner, lower **Avisar depois de** (tell me after) and **Visitar cada página a cada** (visit each page every) in **Ajustes**.
</details>

<details>
<summary><b>What does "Sem conferir" mean?</b></summary>

It means "not checked": the site refused the visit because it took the watchman for a bot, so there is no way to know whether the page is fine. Open it on your phone. If it works, ask whoever runs the site to allow the watchman, or click **É assim mesmo** (it is meant to be like this).
</details>

<details>
<summary><b>How do I get messages on WhatsApp?</b></summary>

WhatsApp does not let an ordinary program send messages. The watchman uses an [Evolution API](https://github.com/EvolutionAPI/evolution-api) server that you already have. It is not an official Meta channel, so avoid using your company's main number. Without that server, ntfy and Telegram are the easiest to set up.
</details>

<details>
<summary><b>How is it different from Uptime Kuma, Upptime and Gatus?</b></summary>

All three are good and free, and they watch much more than pages: servers, databases, network ports. If you look after infrastructure, start with [Uptime Kuma](https://github.com/louislam/uptime-kuma). Vigia de Sites is for people who advertise: it arrives with the click code, recognizes a broken page with nothing to configure, shows the budget at risk and opens with a double-click, with no Docker or server.
</details>

<details>
<summary><b>How do I back it up or move to another computer?</b></summary>

Turn the watchman off in **Ajustes** and copy the `.vigia-de-sites` folder, which is in your user folder. On the new computer, put it in the same place and open the watchman. It holds the passwords for your channels, so do not send it to anyone.
</details>

<details>
<summary><b>Can I set it up with a file, without the dashboard?</b></summary>

Yes. [config.exemplo.toml](config.exemplo.toml) has every option, with comments in Portuguese. Copy it to `.vigia-de-sites/config.toml`, and the watchman notices changes by itself.
</details>

## For developers

Python with the standard library and plain JavaScript. Nothing to install, no build step.

```text
vigia/                engine: visit (rede, checagem), diagnosis (avaliacao), alert rules (incidente),
                      channels (avisos), certificate and domain expiry (validade), rounds (servico)
vigia/tela/           dashboard: HTML, CSS and JavaScript
testes/               unittest tests, with stand-in sites and services on 127.0.0.1
iniciar.pyw           opens the watchman without a window; this is what Abrir o Vigia.cmd calls
config.exemplo.toml   every option, commented
```

| Command | What it does |
|---|---|
| `python -m unittest` | Runs the tests. There are about 240, in one or two minutes |
| `python -m vigia --demo` | Opens the demo |
| `python -m vigia --conferir https://example.com` | Visits the page once and shows the result in the terminal |
| `python -m vigia --pasta data` | Uses another data folder, to test without touching yours |
| `python -m vigia --ajuda` | Shows every option |

On Mac and Linux, the command is `python3`.

`--conferir` (check) exits with 0 when the page is up, 1 when it is down or broken and 2 when it opened with a caveat, which makes it handy in other automations. The webhook channel sends JSON with the title, the text and the data of each event. When a page that was up and down goes down for good, a second `abriu` (opened) arrives with `de_vez` set to `true`. There is still only one `fechou` (closed).

Want to improve something? Start with [CONTRIBUTING.md](.github/CONTRIBUTING.md). Found a security flaw? See [SECURITY.md](.github/SECURITY.md).

## License and credits

Open source under the [MIT license](LICENSE): use it, change it and share it, keeping the copyright notice. The app carries no third-party code ([where each thing comes from](docs/LICENCAS-DE-TERCEIROS.md)).

Made by Maurício Ribeiro.

<!-- outros-projetos -->
## Other projects

All free and open source. The apps speak Portuguese.

<table>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/caneta-de-tela"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/cover-light.png" alt="Caneta de tela: Draw, explain and copy anything on your screen."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/voz-local"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/cover-light.png" alt="Voz Local: Speak. The text shows up where your cursor is."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/limites-das-ias"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/cover-light.png" alt="Limites das IAs: How much is left on Claude, Codex and Antigravity."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/pagina-inteira"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/cover-light.png" alt="Página Inteira: The whole page in one single image."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/dublador-ao-vivo"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/cover-light.png" alt="Dublador ao Vivo: The video speaks English. You hear Portuguese."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/kanban-atividades"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/cover-light.png" alt="Kanban de atividades: Everything you need to do, on one single board."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/invictus-prospect-template"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/cover-light.png" alt="Prospecção B2B (Invictus): A list of local businesses, ready to call."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/negativacao-ia"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/negativacao-ia/main/docs/cover-light.png" alt="Negativação IA: Wasteful search terms leave your ads with your ok."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/agent-skills-ptbr"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/cover-light.png" alt="Skills em português: Ready-made methods that help your agent work better."></picture></a></td>
</tr>
</table>
<!-- fim-outros-projetos -->
