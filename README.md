# panda3d-astron

Make a Panda3D game that lives on a server.

[Astron](https://github.com/Astron/Astron) is the networking server that Panda3D's
distributed objects talk to. You describe your game's objects once in a `.dc`
file, run `astrond`, and Panda keeps those objects in sync between your game
servers and every player's game.

This repo is a friendly companion to our
[Panda3D fork](https://github.com/mghost99/panda3d). It shows how the pieces
fit together, how the connection handshake works, and how to set up the
Astron that goes with the fork. There is a small example cluster you can run in
a minute.

If you have never touched Astron before, start with the quickstart below.

## What's in here

| Where | What it is |
| --- | --- |
| [docs/handshake.md](docs/handshake.md) | Exactly what happens from "connect" to "playing" to "goodbye", with message diagrams. |
| [docs/config.md](docs/config.md) | `astrond.yml` explained, with examples (MongoDB, plain files, two machines) and the options our Astron adds. |
| [docs/syncing-the-world.md](docs/syncing-the-world.md) | How weather, sea and sky are kept the same for everyone. |
| [examples/hello-cluster](examples/hello-cluster) | A tiny game: log in, see a sign that the server changes. Runs end to end. |
| [examples/configs](examples/configs) | Ready-to-copy `astrond.yml` files. |
| [examples/cpp](examples/cpp) | Where the C++ version of the example will live. |
| [examples/environment](examples/environment) | Notes for the built-in weather/sea/sky objects, coming soon. |

## Quickstart

You need three things:

* Python with our Panda3D fork installed (the example uses its `direct` package)
* `astrond`, built from the Astron that goes with the fork (see below)
* [MongoDB](https://www.mongodb.com/) running on its usual port (or use the YAML
  config in [examples/configs/dev-yaml.yml](examples/configs/dev-yaml.yml) and
  skip it)

Run the cluster, each in its own terminal, from `examples/hello-cluster`:

```
astrond astrond.yml     # the server
python ud.py            # the login service (an "UberDOG")
python ai.py            # the game server (an "AI") that owns the sign
python client.py        # a player
```

The player says hello, logs in, and prints the sign every time the AI changes it:

```
client: connected, saying hello
client: server said hello back
client: login says 1 'Welcome, mary!'
client: sign says 'This sign has changed 3 times'
client: sign says 'This sign has changed 4 times'
```

Want it all in one go on spare ports, cleaning up after itself?

```
ASTROND=/path/to/astrond ./examples/hello-cluster/smoke-test.sh
```

## The cast

A few names come up everywhere, so here they are once:

* **Client**: a player's game. It never talks to your other servers directly.
* **Client Agent (CA)**: the front door. Clients connect to it. It checks that
  they are allowed to do what they ask, and passes things along.
* **Message Director (MD)**: the post office inside the cluster. Servers connect
  to it and send messages to each other by channel number.
* **State Server (SS)**: remembers the live objects: where they are, what
  their fields say right now.
* **Database server**: saves objects that should still be there tomorrow.
* **AI**: a game server process you write. It owns objects and runs the rules
  of the world. You can run many.
* **UberDOG**: a game server process with one job and a fixed address, such as
  login. Clients may talk to it before they log in.
* **DC file**: the list of object types and their fields. Everyone must have
  the same one.

## Which Astron?

Our Astron is upstream [Astron](https://github.com/Astron/Astron) plus a short
list of changes: a hello that matches what Panda sends, a DC hash that matches
Panda's, resuming a dropped connection, near-by-only visibility, a worker
thread pool, a few safety limits, and MongoDB settings that let several
database roles share one database. They are all listed, with how to use them,
in [docs/config.md](docs/config.md#what-our-astron-adds).

The changes are small and everything new is off until you turn it on. The Astron
source for the fork is built the usual way (CMake, with the MongoDB driver if
you want that backend).

## A word about the hello

Panda's stock `AstronClientRepository` sends a shorter hello than our Astron
expects. The example's [`hello/net.py`](examples/hello-cluster/hello/net.py)
shows the few lines that fix it. The reason, and the exact bytes, are in
[docs/handshake.md](docs/handshake.md#the-hello).

## Getting help

Open an issue. If a part of the docs confused you, that's a bug in the docs, and
we'd like to know.

## License

This project is released under the Modified BSD License, the same one Panda3D
uses. See [LICENSE](LICENSE) for the full text.
