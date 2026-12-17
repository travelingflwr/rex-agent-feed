# rex-agent-feed

The status of every coding agent running in [Rex](https://www.superlogical.com/rex),
as one JSON file over HTTPS on your tailnet. Point a phone widget, a
dashboard or a script at it and see which agents need you without opening
a terminal.

Claude Code and Codex report what they're doing to the terminal (idle,
working, blocked, done or failed) with the Program Status Protocol, and Rex
keeps that state for every pane. This is a small server that reads it from
Rex and serves it as JSON. It's one Python file with no dependencies.

Made for a Claude Home Screen widget on iPad and iPhone, but anything that
can fetch a URL can use it.

## What it serves

`GET /status.json`:

```json
{
  "generated_at": "2026-12-17T15:20:44+00:00",
  "agents": [
    {
      "session": "work",
      "block": "shell",
      "session_id": "session:…",
      "block_id": "block:…",
      "app": "claude-code",
      "state": "blocked",
      "reported_state": "blocked",
      "kind": "permission",
      "title": null,
      "msg": "Wants to run cargo test",
      "progress": null,
      "updated_at": "2026-12-17T08:20:44-07:00"
    }
  ]
}
```

- `state` is `idle`, `working`, `blocked` (waiting for you), `done` or
  `error`. Treat any other value as `idle`.
- `kind`, on a blocked agent, says what it waits for: `permission`,
  `question` or `auth`.
- `msg` is one line of plain text from the agent.
- **Done turns idle after a day.** An agent reports `done` when its turn
  ends and never that you read the result, so after 24 hours the feed says
  `idle`. `reported_state` keeps what the agent actually said.
- **It always answers 200**, even when Rex isn't running: then `agents` is
  empty and `error` says why. Widget hosts can refuse a URL that answers
  with an error when the widget is installed.
- Answers are cached for 5 seconds.

## Install

You need macOS, Rex, and Python 3 (it comes with the Xcode command line
tools).

```sh
git clone https://github.com/travelingflwr/rex-agent-feed
cd rex-agent-feed
./install.sh
```

The install script adds a LaunchAgent that starts the server at login and
restarts it if it stops. The server listens on `127.0.0.1:7378` only.
`./install.sh uninstall` removes it.

## Reach it from your phone

The server only answers on your Mac. To reach it from another device
without opening it to the internet, publish it on your
[Tailscale](https://tailscale.com) tailnet with HTTPS:

```sh
tailscale serve --bg --https=443 http://127.0.0.1:7378
```

It's then at `https://<your-mac>.<your-tailnet>.ts.net/status.json`, with a
valid certificate, for your devices only. The phone has to be connected to
the tailnet, with the Tailscale app, for the widget to load it.

On a Mac with the Tailscale app from the App Store, the command is
`/Applications/Tailscale.app/Contents/MacOS/Tailscale`. To stop serving,
run `tailscale serve --https=443 off`.

Don't use Tailscale Funnel for this: it would put your agents' status on
the public internet.

## Settings

| Variable | Default | |
| --- | --- | --- |
| `REX_AGENT_FEED_PORT` | `7378` | the port to listen on |
| `REX_BIN` | `rex` on `PATH`, then the Rex app's | the `rex` command to use |

After changing `server.py`, restart it:

```sh
launchctl kickstart -k gui/$(id -u)/com.travelingflwr.rex-agent-feed
```

The log, which only records startups, is `~/Library/Logs/rex-agent-feed.log`.

## See also

[rex-tree](https://github.com/travelingflwr/rex-tree), a live file tree for
Claude Code in Rex, shows the same agents on the folders they work in and
jumps to them.

## License

MIT
