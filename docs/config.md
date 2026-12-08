# Setting up `astrond.yml`

`astrond` reads one YAML file that says which jobs this process does. Each job
is a **role**. The same file can run every role in one process (easy, great for
development), or you can split the roles between several processes and machines.

```
astrond astrond.yml
```

Useful flags: `-L file.log` writes the log to a file, `-l info|warning|security`
sets how chatty it is, `-b` turns off colours.

## Contents

1. [A minimal cluster with MongoDB](#a-minimal-cluster-with-mongodb)
2. [The same cluster with plain YAML files](#the-same-cluster-with-plain-yaml-files)
3. [Two daemons that act as one](#two-daemons-that-act-as-one)
4. [Every setting you'll probably use](#every-setting-youll-probably-use)
5. [What our Astron adds](#what-our-astron-adds)
6. [Staying safe](#staying-safe)
7. [Troubleshooting](#troubleshooting)

## A minimal cluster with MongoDB

This is the one to start from. Save it as `astrond.yml` next to your `game.dc`.
(It's also in [examples/configs/dev-mongodb.yml](../examples/configs/dev-mongodb.yml).)

```yaml
general:
  dc_files:
    - game.dc                     # the same file your Panda code reads

messagedirector:
  bind: 127.0.0.1:7199            # your AI and UberDOG servers connect here

# Objects that always exist. Clients may talk to them before they log in.
uberdogs:
  - id: 4665
    class: LoginManager
    anonymous: true

roles:
  # The front door for players.
  - type: clientagent
    bind: 127.0.0.1:7198
    version: "dev"                # clients must send exactly this
    client:
      add_interest: disabled      # only servers open interests for clients
      heartbeat_timeout: 30000    # drop silent clients after 30 s (ms)
    channels:
      min: 100000000              # one of these numbers is handed to each player
      max: 100999999

  # Keeps live objects, and tells everyone watching about changes.
  - type: stateserver
    control: 402000

  # Saves objects that should live on.
  - type: database
    control: 402001
    generate:
      min: 1000000000             # new saved objects get ids in this range
      max: 1999999999
    backend:
      type: mongodb
      server: mongodb://127.0.0.1:27017/dev
```

How the numbers fit together:

* **`messagedirector.bind`** is where your own server programs connect. In
  Panda: `air.connect('127.0.0.1', 7199)`.
* **`clientagent.bind`** is where players connect. In Panda:
  `cr.connect([URLSpec('tcp://127.0.0.1:7198')], ...)`.
* **`stateserver.control` and `database.control`** are channel numbers your
  servers send to. They are also what you pass to Panda as `serverId`.
* **The ranges must not overlap.** Client channels, the ids your AIs hand out
  (`baseChannel` in Panda), the database's `generate` range, and the control
  channels are all numbers in the same space. Give each its own area.
* **`uberdogs`** says which ids are always-there objects and which dclass they
  are. `anonymous: true` means a player may call it before logging in. Anything
  else needs the player to be ESTABLISHED.
* **`version`** is a free-form string. The hello must match it.

Start MongoDB first (`mongod`), then `astrond`. You will see:

```
INFO: Message Director: Opening listening socket...
INFO: Message Director: Routing on its own thread, handlers on 8 worker threads...
INFO: Client Agent (127.0.0.1:7198): DC hash is 0x1a9ac0
```

That last number is what clients must send. It comes from your `.dc` files.

Astron creates the collections it needs in the MongoDB database named at the
end of `server:` (`dev` above): `astron.objects` for objects and `astron.globals`
for the id counter. Pick a different database name per project.

## The same cluster with plain YAML files

No database server to install. Objects are saved as little files in a folder.
Great for a first try, or tests. Only the `backend` changes:

```yaml
  - type: database
    control: 402001
    generate:
      min: 1000000000
      max: 1999999999
    backend:
      type: yaml
      directory: ./yaml_db        # the folder the files go in
```

(Also in [examples/configs/dev-yaml.yml](../examples/configs/dev-yaml.yml).)
Other backends exist: `mongodb`, `yaml`, and an SQL one (via SOCI) if Astron was
built with it.

## Two daemons that act as one

Put the part players connect to on its own machine. Daemon A runs the message
director and state server. Daemon B joins A's message director and runs the client
agent:

```yaml
# a.yml
general: { dc_files: [game.dc] }
messagedirector:
  bind: 0.0.0.0:7199              # keep this off the public internet!
roles:
  - type: stateserver
    control: 402000
```

```yaml
# b.yml
general: { dc_files: [game.dc] }
messagedirector:
  connect: 10.0.0.5:7199          # where daemon A lives
roles:
  - type: clientagent
    bind: 0.0.0.0:7198
    version: "dev"
    channels: { min: 100000000, max: 100999999 }
```

Both load the same `.dc`. (Files: [two-daemons-a.yml](../examples/configs/two-daemons-a.yml),
[two-daemons-b.yml](../examples/configs/two-daemons-b.yml).)

## Every setting you'll probably use

The Astron that ships with the fork has all of the usual settings. The ones
below are the ones you'll reach for. The new ones are
[further down](#what-our-astron-adds).

### `general`

| Setting | What it does |
| --- | --- |
| `dc_files` | List of `.dc` files. **Order matters**: the same files in a different order give a different hash. |
| `eventlogger` | `host:port` of an event logger, if you run one. |

### `messagedirector`

| Setting | Default | What it does |
| --- | --- | --- |
| `bind` | none | Listen here for other daemons and your game servers. |
| `connect` | none | Join another daemon's message director here instead. |
| `threaded` | `true` | Route messages on a helper thread instead of the main one. |
| `threads` | `0` | **New.** See [below](#threads). |

### `clientagent` role

| Setting | Default | What it does |
| --- | --- | --- |
| `bind` | `0.0.0.0:7198` | Where players connect. |
| `version` | `dev` | The version text clients must send. |
| `manual_dc_hash` | off | See [below](#manual_dc_hash). |
| `haproxy` | `false` | Connections arrive with a HAProxy "PROXY" header with the real address. |
| `channels.min`, `channels.max` | none | The range of channels handed to players. **Required.** |
| `tuning.interest_timeout` | `500` | Milliseconds to wait for an interest to finish opening before carrying on without the stragglers. |

And in its `client:` section:

| Setting | Default | What it does |
| --- | --- | --- |
| `add_interest` | `visible` | Who may open interests: `disabled` (only servers), `visible` (only under a parent the client can see), `enabled` (anyone). |
| `relocate` | `false` | Let a client move objects it owns (`CLIENT_OBJECT_LOCATION`). |
| `heartbeat_timeout` | `0` | Milliseconds of silence before a client is dropped. `0` = never. |
| `send_hash`, `send_version` | `true` | Put the server's hash and version in the mismatch message. Turn off in production if you'd rather not tell strangers. |
| `write_buffer_size` | 256 KiB | How much we'll hold for a slow client before dropping it. |
| `write_timeout_ms` | `5000` | How long a send may take before dropping a client. |

### `stateserver` role

`control`: the channel to send to.

### `database` role

| Setting | What it does |
| --- | --- |
| `control` | The channel to send to. |
| `generate.min`, `generate.max` | Ids for new objects. Pick a range nothing else uses. |
| `broadcast` | Tell watchers about changes to saved objects (default on). |
| `backend.type` | `mongodb`, `yaml` or SQL. |

### `dbss` role

A state server for saved objects, so database objects can be "alive" and watched
like any other. Needs `database:` (the database's control channel) and `ranges`.

### `eventlogger` role

Collects log events over UDP: `bind`, `output` (a time-format file name), and
`rotate_interval`.

## What our Astron adds

Every item here is **off, or harmless, until you use it.** Setting names are exactly
as they appear in the config. All of them are tried together in
[examples/configs/everything-we-added.yml](../examples/configs/everything-we-added.yml).

### New settings

| Setting | Where | Default | In one line |
| --- | --- | --- | --- |
| [`threads`](#threads) | `messagedirector` | `0` | How many worker threads run handlers |
| [`reconnect_timeout`](#reconnect_timeout-and-reconnect_buffer) | `clientagent` → `client` | `0` (off) | Keep a dropped session this many ms so the player can come back |
| [`reconnect_buffer`](#reconnect_timeout-and-reconnect_buffer) | `clientagent` → `client` | 4 MiB | Most a sleeping session will hold for the player |
| [`spatial.zones`](#spatial) | `clientagent` | empty (off) | Zones where players only see what is near them |
| [`spatial.view_distance`](#spatial) | `clientagent` | `10000` | How far a player sees |
| [`spatial.enemy_classes`](#spatial) | `clientagent` | empty | dclass names that use the shorter distance |
| [`spatial.enemy_distance`](#spatial) | `clientagent` | `8000` | The shorter distance |
| [`collection`](#collection-and-globals_id) | database `mongodb` backend | `astron.objects` | Where this role keeps its objects |
| [`globals_id`](#collection-and-globals_id) | database `mongodb` backend | `GLOBALS` | Which counter document this role uses for ids |

### `threads`

```yaml
messagedirector:
  threaded: true
  threads: 0
```

Messages are routed by one thread, but the **work** each server role does with them
runs on a pool of worker threads. `threads` sets how many. `0` means one per
CPU core, but never fewer than two.

How ordering stays correct: every receiver (a player, an object, a database
role) gets its own "lane". A lane does one thing at a time, in the order
things were sent. Different lanes run at once. A sender's next message is
only sent after the last one has been handled everywhere, so "create the object,
then update it" always works. If you want it all on one thread, set
`threaded: false`.

One more thing worth knowing: only **players'** waiting messages are capped
(4096 messages or 16 MB per sender; past that they are dropped). Your own
servers' messages are never dropped. So an AI that creates thousands of objects
the moment it starts is fine.

### `reconnect_timeout` and `reconnect_buffer`

```yaml
clientagent:
  client:
    reconnect_timeout: 20000      # keep a dropped session for 20 s
    reconnect_buffer: 4194304     # and hold up to 4 MiB of news for it
```

`reconnect_timeout` is in milliseconds. `0` (the default) turns resuming off.
When on, a logged-in player whose connection drops falls asleep instead of
leaving. They keep their interests, session objects and channels. Whatever the
server would have sent is held, up to `reconnect_buffer` bytes. If they reconnect
with the right session id and token in time, they get everything they missed,
in order. If not, the session ends just as if they had left, and the usual
clean-up runs.

Turning it on changes the wire in two small ways, both described in
[handshake.md](handshake.md#coming-back-after-a-dropped-connection): the hello
carries a connection id, and the server's heartbeat reply carries a token. The
hello has the extra fields whether or not resuming is on.

Costs: each sleeping session keeps its memory, and at most 1024 can sleep at once
(past that, extra dropped sessions simply end). Pick a timeout that fits.

### `spatial`

```yaml
clientagent:
  spatial:
    zones: "5, 6"                 # zone numbers, under any parent
    view_distance: 10000
    enemy_classes: "DistributedMonster"
    enemy_distance: 8000
```

For big open worlds. Normally an interest shows a player **everything** in the
zone. For zones listed in `spatial.zones`, the Client Agent still knows
about every object, but only sends the ones **within range** of the player's
"view object" (for example their ship or their avatar). Objects arrive as the
player gets near and leave (with a little slack, 5% or 200 units, whichever is more, so they don't flicker) when
the player moves away.

How it works:

* **Positions** come from the objects' own fields. The Client Agent watches
  for fields named `setX` and `setY` (or `setComponentX` and `setComponentY`),
  each taking one number, either on their own or inside a molecular field.
  Name your position fields that way and it just works. An object whose position
  isn't known yet is left as it is until it has one.
* **The view object** is set by a server with the message
  `CLIENTAGENT_SET_SPATIAL_VIEW` (1300) to the player's channel:
  `uint32 view object doId, uint32 view distance, uint32 enemy distance`. Until
  it is set (or if it is `0`), a player sees **nothing** in a spatial zone. The
  distances there override the config values for that player.
* **Two distances.** Classes named in `enemy_classes` use `enemy_distance`; everything
  else uses `view_distance`. Handy for "I should see another ship from far
  away but only see monsters when they are close".
* The units are whatever your game uses for X and Y.
* Zones not in the list behave exactly as before.

Players that are moving cause a re-check at least every 100 units.

### `collection` and `globals_id`

```yaml
backend:
  type: mongodb
  server: mongodb://127.0.0.1:27017/dev
  collection: dev.objects         # default: astron.objects
  globals_id: DEV                 # default: GLOBALS
```

Lets several `database` roles share one MongoDB database without stepping on each
other. Each role keeps its objects in its own collection (`collection`) and
its id counter in its own document in `astron.globals` (`globals_id`). Two roles
with the same settings would share ids and objects, so give each role its own
pair. With neither set, you get the old behaviour.

### Behaviour changes (nothing to configure)

**Hello and the DC hash**

* The hello has extra fields for resuming. See [the hello](handshake.md#the-hello).
* The Client Agent works out Panda's DC hash itself and logs it at start-up
  (`DC hash is 0x...`). Panda clients match without `manual_dc_hash`.
  Keywords declared by `keyword` lines in the `.dc` are treated the way Panda
  treats them, so the hashes agree.
* If your `.dc` can't be hashed the Panda way (a class with a constructor, or a
  `float32`), the log says so and you need `manual_dc_hash`.

**Interests**

* A client may hold **256** interests (upstream: 64), so a game can open one per
  object it sees. One interest may name up to **512** zones.
* A client may always *close* an interest it holds, even after the parent has
  left its view. (Walking out of an area removes the old interest after leaving
  it, and used to eject the player.)
* A server-opened interest whose zones answer very fast no longer starts a
  timer on an interest that's already finished. That used to crash `astrond`.

**State server**

* `STATESERVER_OBJECT_SET_AI` naming an object's *current* AI now counts as setting it
  on purpose. Before, it was ignored, and a later move under a parent with a
  different AI would take the object away from it.

**Safety and robustness**

* Strings and blobs longer than 65,535 bytes are checked at their real length
  before being written. A zero-length network frame disconnects the sender
  instead of being read.
* A truncated datagram while loading an object ends that load cleanly instead of
  leaving it half-made.
* Several thread-safety fixes: channel numbers are handed out under a lock,
  timers are reference counted, and datagrams use the normal memory source so a
  message made on one thread can be freed on another. (These fixed rare aborts
  under load.)
* Sockets ask for 256 KiB buffers.

**Wire numbers added**

| Number | Name | Who sends it | Body |
| --- | --- | --- | --- |
| 1300 | `CLIENTAGENT_SET_SPATIAL_VIEW` | a server, to a client's channel | `uint32 view object, uint32 view distance, uint32 enemy distance` |

(`CLIENT_HEARTBEAT` (5) from the server, with a `uint64` token, is also new, but
it only appears when `reconnect_timeout` is on.)

## Staying safe

* **Never expose the message director.** `messagedirector.bind` should be
  `127.0.0.1` or a private address. Anyone who can talk to it can do anything.
* Set `add_interest: disabled` if you can, and open interests from your servers.
  It's the shortest way to make sure a player only ever sees what you chose.
* Mark only the fields players really send as `clsend` (or `ownsend`). The Client
  Agent trusts the `.dc` about this.
* Use a real `version` and bump it when the client changes.
* Turn `send_hash` and `send_version` off in production.
* Put TLS in front of the client agent for public games (a `tls:` section with
  `certificate` and `key_file`, or a TLS-terminating proxy).
* Keep secrets (database passwords, keys) out of files you commit. Put the
  connection string in a file that isn't in git.

## Troubleshooting

| You see | It means |
| --- | --- |
| Client ejected with **125** | DC hash mismatch. Read the number in `astrond`'s start-up log and compare. Check `dc_files` order and that both sides have the same file. |
| Client ejected with **124** | Version mismatch. Check `version:`. |
| Ejected with **109** right after connect | Probably the stock Panda hello. See [the hello](handshake.md#the-hello). |
| `Interest operation timed out; forcing.` | The interest's parent object doesn't exist, or the AI that owns it is gone. |
| `Received server-side field update for unknown object N` | A field update arrived for an object the client doesn't have an interest in. Usually the client's interest never opened. |
| Client ejected with **345** | No heartbeat. Start Panda's with `cr.startHeartbeat()`. |
| Ejected with **115** | Too many interests or zones, or `add_interest` doesn't allow it. |
| Ejected with **118** | The field isn't `clsend` (or `ownsend` and owned). |
| `DC hash is 0x...` but then "use something Panda cannot hash" | Set `manual_dc_hash`. |
