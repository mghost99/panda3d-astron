# The handshake, step by step

This page walks through everything that happens between a player starting the
game and the player closing it. Every message is named, and the bytes are shown
where it matters, so you can write a client in any language (or in C++) and
know it will be understood.

Everything here was checked against a real running `astrond`.

## Contents

1. [The basics](#the-basics)
2. [The big picture](#the-big-picture)
3. [The hello](#the-hello)
4. [Logging in through an UberDOG](#logging-in-through-an-uberdog)
5. [Interests, zones and objects showing up](#interests-zones-and-objects-showing-up)
6. [Keeping the connection alive](#keeping-the-connection-alive)
7. [Updates while playing](#updates-while-playing)
8. [Saying goodbye, or being shown the door](#saying-goodbye-or-being-shown-the-door)
9. [Coming back after a dropped connection](#coming-back-after-a-dropped-connection)
10. [How servers (AIs and UberDOGs) connect](#how-servers-ais-and-uberdogs-connect)
11. [Cheat sheet](#cheat-sheet)

## The basics

**Framing.** Every message on a client connection is a length followed by that
many bytes. The length is a `uint16` (little endian), so one message can be at
most 65,535 bytes. The bytes start with a `uint16` message type:

```
+--------------+--------------+----------------------+
| length       | message type | body                 |
| uint16       | uint16       | (depends on the type)|
+--------------+--------------+----------------------+
```

**Numbers** are little endian. A **string** is a `uint16` length and then that
many bytes. A **doId** (object id), a **parent** and a **zone** are `uint32`.
A **channel** is `uint64`.

**Client states.** The Client Agent keeps each connection in one of three
states, and only allows certain messages in each:

| State | Number | What the client may do |
| --- | --- | --- |
| NEW | 0 | Say hello. Nothing else. |
| ANONYMOUS | 1 | Talk to the UberDOGs marked `anonymous`, send heartbeats, leave. |
| ESTABLISHED | 2 | Everything a normal player does. |

A new connection starts at NEW. A good hello moves it to ANONYMOUS. An
UberDOG (not the client!) moves it to ESTABLISHED once it has decided the
player may in. The client can't skip ahead on its own; that is the whole point.

## The big picture

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant CA as Client Agent
    participant UD as UberDOG<br/>(login)
    participant SS as State Server
    participant AI as AI

    C->>CA: CLIENT_HELLO (dc hash, version)
    CA-->>C: CLIENT_HELLO_RESP
    Note over CA: state: NEW → ANONYMOUS
    C->>CA: CLIENT_OBJECT_SET_FIELD (login manager, login)
    CA->>UD: field update, sender = this client's channel
    UD-->>C: loginResponse (through the CA)
    UD->>CA: CLIENTAGENT_SET_STATE (ESTABLISHED)
    Note over CA: state: ANONYMOUS → ESTABLISHED
    UD->>CA: CLIENTAGENT_ADD_INTEREST (parent, zone)
    CA->>SS: who is in this zone?
    SS-->>CA: objects (made earlier by the AI)
    CA-->>C: CLIENT_ADD_INTEREST (server opened one for you)
    CA-->>C: CLIENT_ENTER_OBJECT_REQUIRED(_OTHER) × each object
    CA-->>C: CLIENT_DONE_INTEREST_RESP
    AI->>SS: field changes
    SS-->>CA: CLIENT_OBJECT_SET_FIELD
    CA-->>C: CLIENT_OBJECT_SET_FIELD
    C->>CA: CLIENT_HEARTBEAT (every few seconds)
    C->>CA: CLIENT_DISCONNECT
```

The sections below take each arrow in turn.

## The hello

The first thing a client sends, always.

```mermaid
sequenceDiagram
    participant C as Client
    participant CA as Client Agent
    C->>CA: TCP connect
    C->>CA: CLIENT_HELLO (1)
    alt hash and version match
        CA-->>C: CLIENT_HELLO_RESP (2)
        Note over CA: now ANONYMOUS
    else version differs
        CA-->>C: CLIENT_EJECT (4), code 124, then closes
    else hash differs
        CA-->>C: CLIENT_EJECT (4), code 125, then closes
    end
```

### What the client sends

```
CLIENT_HELLO (1)
  uint16  message type = 1
  bool    resuming          (uint8: 0 or 1)
  uint64  connection id     (a random number the client picks; 0 means "I don't care")
  uint64  resume token      (ONLY present if resuming = 1)
  uint32  dc hash
  string  version
```

This is the one place where our Astron differs from what Panda sends by
default. Stock Panda's `AstronClientRepository.sendHello` writes just the
message type, the hash and the version. Our Astron reads the extra
`resuming` flag and `connection id` first, because they make
[resuming a dropped connection](#coming-back-after-a-dropped-connection)
possible. The example does it in a few lines:

```python
class ClientRepository(AstronClientRepository):
    def sendHello(self, version_string):
        dg = PyDatagram()
        dg.add_uint16(CLIENT_HELLO)
        dg.add_bool(False)                  # not resuming
        dg.add_uint64(self.connectionId)    # 0 is fine if you don't need resume
        dg.add_uint32(self.get_dc_file().get_hash())
        dg.add_string(version_string)
        self.send(dg)
```

If you leave the extra fields out, the Client Agent reads your hash and
version as the flag and ID. You will most likely be ejected straight away with
code 109 (the message ended too soon), or with a hash or version mismatch that
makes no sense. If you ever see that right after connecting, this is the
first thing to check.

### The DC hash

The hash is a number made from your `.dc` files. It is how the server knows the
client and the server agree on what every object and field is. Add a field on
one side and not the other, and every field number after it means something
different. So the hello refuses to go on if they differ.

Our Astron works the hash out **the same way Panda does**, so a Panda client
matches with nothing to configure. When `astrond` starts it prints the number it
expects:

```
INFO: Client Agent (127.0.0.1:7198): DC hash is 0x1a9ac0
```

If your client says something else, you'll get eject code 125, and the message
tells you both numbers (unless you turned `send_hash` off):

```
Client DC hash mismatch: client=0xdead, server=0x1a9ac0
```

Two cases the hash can't cover. If your `.dc` uses something Panda's old hash
can't describe (a class with a constructor, or a `float32`), Astron says so in
its log and no client will match. Put the number your client computes in the
config as `manual_dc_hash`. See [config.md](config.md#manual_dc_hash).

### The version

A free-form string you pick. The client must send the same text as the Client
Agent's `version:` setting. Use it to turn away old builds of your game
even when the `.dc` hasn't changed. A mismatch gives eject code 124.

(The check order is: version first, then hash.)

### What the server sends back

`CLIENT_HELLO_RESP` (2), with no body. The connection is now ANONYMOUS. If you
send anything but a hello first, you are dropped with `CLIENT_DISCONNECT_NO_HELLO`
(107).

## Logging in through an UberDOG

An UberDOG is an object that is always there, at an id you pick in the config:

```yaml
uberdogs:
  - id: 4665
    class: LoginManager
    anonymous: true        # clients may talk to it before they log in
```

The client doesn't need to be told that it exists. It just sends a field update
to that id. Here is the whole login in the example:

```mermaid
sequenceDiagram
    participant C as Client
    participant CA as Client Agent
    participant UD as UberDOG (LoginManager, id 4665)

    C->>CA: CLIENT_OBJECT_SET_FIELD(120): doId 4665, field "login", "mary"
    Note over CA: allowed: 4665 is an anonymous UberDOG<br/>and "login" is marked clsend
    CA->>UD: STATESERVER_OBJECT_SET_FIELD, sender = client's channel
    Note over UD: check the name, password, token...
    UD->>CA: field "loginResponse" to the client's channel
    CA-->>C: CLIENT_OBJECT_SET_FIELD(120): "loginResponse"
    UD->>CA: CLIENTAGENT_SET_STATE (1000): 2 = ESTABLISHED
    UD->>CA: CLIENTAGENT_ADD_INTEREST (1200): id 1, parent 1000, zone 1
```

A few things to know:

* **The client is only allowed to call fields marked `clsend`.** Anything else is
  an eject (`CLIENT_DISCONNECT_FORBIDDEN_FIELD`, 118). The same goes for fields
  that don't exist or don't pass their constraints (127). The Client Agent
  checks every update; the UberDOG never has to.
* **The UberDOG knows who is calling** from the sender of the message. It's the
  channel the Client Agent made up for this connection (the example's first
  client got 100000000, the start of the `channels` range). To reply, send to
  that channel.
* **Changing who the client "is".** `CLIENTAGENT_SET_CLIENT_ID` (1001, `uint64`
  channel) swaps the client's channel for one you choose, such as one built from
  an account number. From then on every message from this player carries it, so
  an AI can tell whose avatar sent an update without asking anyone.
* **Making the client's own objects stay with them.** `CLIENTAGENT_ADD_SESSION_OBJECT`
  (1012, `uint32` doId) marks an object (such as an avatar) as part of the
  session. It is deleted when they disconnect, and if it is deleted from
  somewhere else the client is dropped.
* **Ownership.** `STATESERVER_OBJECT_SET_OWNER` gives a client the right to send
  `ownsend` fields on an object, and sends it the owner version of the object
  (`CLIENT_ENTER_OBJECT_REQUIRED_OWNER`, 172).

Server messages that move the client along:

| Message | Number | Body | What it does |
| --- | --- | --- | --- |
| `CLIENTAGENT_SET_STATE` | 1000 | `uint16 state` | ANONYMOUS (1) / ESTABLISHED (2) |
| `CLIENTAGENT_SET_CLIENT_ID` | 1001 | `uint64 channel` | New sender id for this client |
| `CLIENTAGENT_SEND_DATAGRAM` | 1002 | `blob datagram` | Send your own raw message to the client |
| `CLIENTAGENT_EJECT` | 1004 | `uint16 code, string reason` | Kick with an explanation |
| `CLIENTAGENT_DROP` | 1005 | | Close silently |
| `CLIENTAGENT_ADD_SESSION_OBJECT` | 1012 | `uint32 doId` | Tie an object to the session |
| `CLIENTAGENT_ADD_INTEREST` | 1200 | `uint16 id, uint32 parent, uint32 zone` | Open an interest for the client |
| `CLIENTAGENT_REMOVE_INTEREST` | 1203 | `uint16 id` | Close one |

These are sent to the client's channel, with your own channel as the sender.
Panda's `AstronInternalRepository` has helpers: `setClientState`, `eject`,
`clientAddSessionObject`, `clientAddInterest`, and so on.

When an interest finishes opening, the Client Agent tells whoever asked
with `CLIENTAGENT_DONE_INTEREST_RESP` (1204). Panda doesn't have a name for it
yet, so the example just ignores it.

## Interests, zones and objects showing up

Every object lives at a **location**: a parent object and a zone number under it.
A client sees an object by having an **interest** in its location.

```
doId 1000  (the world)
├── zone 1  ← the player opened an interest here
│     └── sign (doId 10000001)
└── zone 2
      └── ...
```

An interest has a small id the client picks (1, 2, 3...), a parent, and one or
more zones. Opening one is a conversation:

```mermaid
sequenceDiagram
    participant C as Client
    participant CA as Client Agent
    participant SS as State Server

    Note over C,CA: Either the client asks...
    C->>CA: CLIENT_ADD_INTEREST (200): context, id, parent, zone
    Note over C,CA: ...or a server asks on its behalf (add_interest: disabled)
    CA-->>C: CLIENT_ADD_INTEREST (200): same shape, "you now have this one"

    CA->>SS: STATESERVER_OBJECT_GET_ZONES_OBJECTS (to the parent)
    SS-->>CA: every object there
    CA-->>C: CLIENT_ENTER_OBJECT_REQUIRED (142) / _OTHER (143)<br/>doId, parent, zone, dclass, required fields...
    CA-->>C: CLIENT_DONE_INTEREST_RESP (204): context, id
    Note over CA,C: from now on: changes to those objects flow to the client
```

Things worth knowing:

* **The parent has to be a real object.** The Client Agent finds the zone's
  contents by asking the parent. If nothing exists at that doId, nobody
  answers, and after `interest_timeout` (500 ms by default) the Client Agent
  gives up and carries on without it ("Interest operation timed out; forcing").
  The example's AI makes a small `DistributedWorld` object at doId 1000 just
  to be the parent. This is the single most common first-time trap.
* **Entry messages carry the required fields**, in the order the `.dc` lists them.
  `_OTHER` also carries the optional `ram` fields that have been set.
* **After the done message**, anything that happened in those zones while the
  interest was opening is delivered, in order. Nothing is lost between "list
  the zone" and "now follow it".
* **Objects leave** with `CLIENT_OBJECT_LEAVING` (132, `uint32 doId`) when they
  are deleted or the interest goes away. If the object moves to another zone the
  client still has an interest in, it gets `CLIENT_OBJECT_LOCATION` (140)
  instead.
* **Who may open interests?** The Client Agent's `add_interest` setting.
  `disabled` means only servers can (the safest, and what the example uses).
  `visible` means a client may only open an interest under a parent it can
  already see. `enabled` means anything goes.
* **Limits.** One interest can hold up to 512 zones, and a client up to 256
  interests. Go over and you are ejected with 115
  (`CLIENT_DISCONNECT_FORBIDDEN_INTEREST`).
* **Closing an interest** is always allowed, even if the parent has since left
  view. (Moving between areas drops the old area just after leaving it.)

Opening several zones at once uses `CLIENT_ADD_INTEREST_MULTIPLE` (201):
context, interest id, parent, `uint16` zone count, then that many `uint32` zones.

### Only the near ones

Normally an interest shows everything in the zone. For big open zones, our Astron
can show only what is **close to the player**, a setting called
[spatial zones](config.md#spatial). A server tells the Client Agent where the
player's "eyes" are with `CLIENTAGENT_SET_SPATIAL_VIEW` (1300):

```
CLIENTAGENT_SET_SPATIAL_VIEW (1300)
  uint32  view object doId     (0 = see nothing in a spatial zone)
  uint32  view distance
  uint32  distance for "enemy" classes
```

Objects in a spatial zone are known to the Client Agent, but only sent to the
client (with the usual enter message) when they come within range, and sent a
`CLIENT_OBJECT_LEAVING` when they drift away (with a little slack so nothing
flickers at the edge).

## Keeping the connection alive

```mermaid
sequenceDiagram
    participant C as Client
    participant CA as Client Agent
    loop every few seconds
        C->>CA: CLIENT_HEARTBEAT (5)
    end
    Note over CA: nothing for heartbeat_timeout ms?
    CA-->>C: CLIENT_EJECT (4): code 345 "Server timed out while waiting for heartbeat."
```

* `CLIENT_HEARTBEAT` (5) has no body.
* The timeout is the Client Agent's `heartbeat_timeout` setting, in milliseconds.
  `0` (the default) means never time out. Send your first one soon after the hello.
* Panda's client can do the sending for you: `cr.startHeartbeat()`. The
  interval comes from the `heartbeat-interval` setting (see Panda's config).
  Make it shorter than the server's timeout.
* If you turned on [resuming](#coming-back-after-a-dropped-connection), the
  server answers established clients' heartbeats with its own `CLIENT_HEARTBEAT`
  that carries a `uint64` token. Panda's client needs to know about that, so
  the example registers a handler for it.

## Updates while playing

* **Client → server:** `CLIENT_OBJECT_SET_FIELD` (120): `uint32 doId`,
  `uint16 field number`, then the value, packed as the `.dc` says. The Client
  Agent rejects it unless the field is `clsend`, or `ownsend` on an object the
  client owns.
* **Server → client:** the same message (120), or `CLIENT_OBJECT_SET_FIELDS`
  (121) with several, for any field marked `broadcast` (everyone watching) or
  `ownrecv` (the owner).
* **AI → everybody:** the AI sends `STATESERVER_OBJECT_SET_FIELD` to the object's
  channel; the State Server remembers it (if the field is `ram`) and passes it
  to everybody who is watching. That's what keeps late joiners correct: they get
  the current values on entry.

## Saying goodbye, or being shown the door

```mermaid
sequenceDiagram
    participant C as Client
    participant CA as Client Agent
    participant SS as State Server

    rect rgb(235,245,235)
    Note over C,CA: A polite goodbye
    C->>CA: CLIENT_DISCONNECT (3)
    CA->>CA: closes the socket
    Note over CA: session objects deleted,<br/>post-remove messages sent
    CA->>SS: STATESERVER_OBJECT_DELETE_RAM ...
    end

    rect rgb(250,235,235)
    Note over C,CA: Being kicked
    CA-->>C: CLIENT_EJECT (4): uint16 code, string reason
    CA->>CA: closes the socket
    end
```

* **Client leaves:** `CLIENT_DISCONNECT` (3), no body, then close the socket.
* **Server kicks:** the Client Agent sends `CLIENT_EJECT` (4) with a `uint16`
  code and a `string` reason, and closes. A server process can ask for this on
  purpose with `CLIENTAGENT_EJECT` (1004). `CLIENTAGENT_DROP` (1005) closes with no
  explanation at all.
* **Dropped without a goodbye** (the player's wifi went away): the Client Agent
  sees the socket close. Unless [resuming](#coming-back-after-a-dropped-connection)
  is on, the session ends right away: its session objects are deleted and its
  post-remove messages (see below) are sent.

Eject codes you will see:

| Code | Meaning |
| --- | --- |
| 1 | Generic |
| 106 | A datagram too big |
| 107 | First message wasn't a hello |
| 108 | Message type not allowed in this state |
| 109 | Datagram ended too soon |
| 113 | Anonymous client did something it may not |
| 115 | Interest not allowed (too many, or not visible) |
| 117 | Update for an object the client doesn't know |
| 118 | Field the client may not send |
| 119 | Relocate the client may not do |
| 124 | Wrong version |
| 125 | Wrong DC hash |
| 127 | Field value broke its constraint |
| 153 | A session object was deleted |
| 345 | No heartbeat |
| 347, 348 | Network error sending or reading |

`CLIENTAGENT_ADD_POST_REMOVE` (1110, `blob datagram`) hangs a message on the
client that is sent automatically when it goes away, for any reason. That is
the trick for "mark this player as offline" without anyone having to notice.

## Coming back after a dropped connection

Optional, and **off by default**. Turn it on with `reconnect_timeout` (see
[config.md](config.md#reconnect_timeout-and-reconnect_buffer)).

The idea: when a logged-in player's connection drops, the session does not end.
It "falls asleep": it keeps its channels, interests and session objects, and
holds on to the messages it would have sent. If the same player reconnects soon
enough, they pick up where they were and get everything they missed.

```mermaid
sequenceDiagram
    participant C as Client
    participant CA as Client Agent

    C->>CA: CLIENT_HELLO (resuming=0, connection id = X)
    CA-->>C: CLIENT_HELLO_RESP
    Note over C,CA: ...logs in, becomes ESTABLISHED...
    C->>CA: CLIENT_HEARTBEAT
    CA-->>C: CLIENT_HEARTBEAT + uint64 token T
    Note over C,CA: connection drops (no CLIENT_DISCONNECT)
    Note over CA: session sleeps, holding messages<br/>(up to reconnect_buffer bytes,<br/>for reconnect_timeout ms)
    C->>CA: new TCP connection
    C->>CA: CLIENT_HELLO (resuming=1, connection id = X, token = T, hash, version)
    CA-->>C: CLIENT_HELLO_RESP
    CA-->>C: everything it held, in order
    Note over C,CA: heartbeats start again
```

* The **connection id** is any random `uint64` the client picks once and sends
  in every hello. Don't use 0 if you want to resume.
* The **token** is a secret the server hands out in the heartbeat reply of an
  established client. Keep the latest one. Without the right token, nobody can
  take over a session just by knowing the id.
* A wrong token (or an id that isn't asleep) is rejected with an eject and a
  plain "That session can't be resumed." The sleeping session is **not**
  hurt by a wrong guess.
* The session ends for real when `reconnect_timeout` runs out, when it would
  hold more than `reconnect_buffer` bytes, or when it is kicked.
* Quiet disconnects (the client sent `CLIENT_DISCONNECT`, or was ejected) never
  sleep. Only a lost connection does.

## How servers (AIs and UberDOGs) connect

Servers don't say hello and don't go through the Client Agent. They open a TCP
connection straight to the Message Director (port 7199 in the examples) and
start sending messages. Anyone who can reach that port can do **anything**,
so keep it private (bind it to `127.0.0.1` or a private network).

The same length-then-bytes framing is used. A server datagram looks like this
(messages for the Message Director itself go to channel 1 and have no sender):

```
uint8    number of recipient channels
uint64   recipient channel × that many
uint64   sender channel
uint16   message type
...      body
```

The first thing a server does is claim a channel of its own with
`CONTROL_ADD_CHANNEL` (9000). Messages sent to a channel go to everyone who has
claimed it. Panda's `AstronInternalRepository.connect(host, port)` does all of
this for you. Other channels that matter:

* An **object's own channel** is its doId. Updates for an object are sent there.
* A **location channel** is `(parent << 32) | zone`. Clients with an interest
  listen there, so one message reaches everyone who can see a zone.
* A State Server and database each listen on their `control` channel (402000 and
  402001 in the examples). To make an object, send
  `STATESERVER_CREATE_OBJECT_WITH_REQUIRED` (2000) there.
* `CONTROL_ADD_POST_REMOVE` (9010) hangs a message on the *server's* connection:
  if it ever vanishes, the message is sent. Panda uses it so that when an AI
  crashes, `STATESERVER_DELETE_AI_OBJECTS` goes out and the State Server cleans
  up that AI's objects.

> **Heads up if you restart an AI.** That clean-up message is keyed on the
> AI's channel. If two copies of an AI share a channel (the same `baseChannel`),
> the old one's clean-up can remove objects the new one just made. Let the old
> one go completely before starting the new one, and give different AIs different
> `baseChannel` numbers.

## Cheat sheet

Client to server:

| Message | Number | Body |
| --- | --- | --- |
| `CLIENT_HELLO` | 1 | `bool resuming, uint64 connection id, [uint64 token], uint32 dc hash, string version` |
| `CLIENT_DISCONNECT` | 3 | |
| `CLIENT_HEARTBEAT` | 5 | |
| `CLIENT_OBJECT_SET_FIELD` | 120 | `uint32 doId, uint16 field, value` |
| `CLIENT_OBJECT_LOCATION` | 140 | `uint32 doId, uint32 parent, uint32 zone` (relocate, if allowed) |
| `CLIENT_ADD_INTEREST` | 200 | `uint32 context, uint16 id, uint32 parent, uint32 zone` |
| `CLIENT_ADD_INTEREST_MULTIPLE` | 201 | `uint32 context, uint16 id, uint32 parent, uint16 count, uint32 zone × count` |
| `CLIENT_REMOVE_INTEREST` | 203 | `uint32 context, uint16 id` |

Server to client:

| Message | Number | Body |
| --- | --- | --- |
| `CLIENT_HELLO_RESP` | 2 | |
| `CLIENT_EJECT` | 4 | `uint16 code, string reason` |
| `CLIENT_HEARTBEAT` | 5 | `uint64 token` (only when resuming is on) |
| `CLIENT_OBJECT_SET_FIELD` | 120 | `uint32 doId, uint16 field, value` |
| `CLIENT_OBJECT_SET_FIELDS` | 121 | `uint32 doId, uint16 count, [uint16 field, value] × count` |
| `CLIENT_OBJECT_LEAVING` | 132 | `uint32 doId` |
| `CLIENT_OBJECT_LEAVING_OWNER` | 161 | `uint32 doId` |
| `CLIENT_OBJECT_LOCATION` | 140 | `uint32 doId, uint32 parent, uint32 zone` |
| `CLIENT_ENTER_OBJECT_REQUIRED` | 142 | `uint32 doId, parent, zone, uint16 dclass, required fields` |
| `CLIENT_ENTER_OBJECT_REQUIRED_OTHER` | 143 | same, then `uint16 count, [uint16 field, value] × count` |
| `CLIENT_ENTER_OBJECT_REQUIRED_OWNER` | 172 | same as 142, owner's view |
| `CLIENT_ENTER_OBJECT_REQUIRED_OTHER_OWNER` | 173 | same as 143, owner's view |
| `CLIENT_ADD_INTEREST` | 200 | the server opened an interest for you |
| `CLIENT_DONE_INTEREST_RESP` | 204 | `uint32 context, uint16 id` |

Ready to see these bytes go by? Run the [example](../examples/hello-cluster)
and read `hello/net.py`: it's about sixty lines.
