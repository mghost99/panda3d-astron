# Syncing the world: weather, sea and sky

> **Status: coming soon.** The weather, sky and sea pieces, and the networked
> objects that carry them, are still being built in our Panda3D fork. This page
> explains the plan and how it fits Astron, so you can see how it will work, and
> so you can do the same by hand for your own things today. Anything marked
> **(planned)** may change before it lands. The parts that already exist (the
> handshake, interests, field updates, Panda's clock tools) are real and
> described in [handshake.md](handshake.md).

## The idea in one minute

The weather isn't a thing you want to send a thousand times a second. It is a
*recipe*. If everybody has the same recipe and the same clock, everybody
cooks the same sky.

So the server only sends three kinds of small news:

1. **A seed**: one number that decides the "random" parts (where clouds form,
   when gusts hit, when a storm rolls in). Same seed, same weather.
2. **A clock**: what time the weather is at, and how fast it is running.
3. **Keyframes**: every so often, a small snapshot of the big values
   (temperature, wind, storm strength). Clients glide towards these rather than
   jumping.

Between news, every client works out the weather on its own. That is cheap for
the network, and it looks smooth even on a bad connection.

## Who does what

```mermaid
flowchart LR
    subgraph Server
        AI["AI<br/>owns the environment object<br/>(seed, clock, keyframes)"]
        SS["State Server"]
        CA["Client Agent"]
        AI -->|field updates| SS --> CA
    end
    CA -->|enter: seed + clock + latest keyframe| P1["Player 1"]
    CA -->|keyframe updates| P1
    CA -->|enter: seed + clock + latest keyframe| P2["Player 2<br/>(joined late)"]
    CA -->|keyframe updates| P2
    P1 --- W1["weather + sea + sky<br/>(local, deterministic)"]
    P2 --- W2["weather + sea + sky<br/>(local, deterministic)"]
```

* The **AI** is the only one who decides the weather. It is the *owner*.
* The **State Server** remembers the latest values, so a player who joins late
  is brought up to date the moment the object enters their view.
* The **Client Agent** passes the news along, only to players who can see the
  object (they have an interest in its zone).
* Each **player's game** runs the same weather code on the same inputs. Nothing
  in the weather code asks the network anything.

## What the engine pieces give you

Two parts of the fork are built for exactly this. Both are meant to know nothing
about networking, so they work offline as well.

* **`panda3d.environment`** *(planned)* holds the weather: temperature, wind,
  clouds, storms.
* **`panda3d.world`** *(planned)* holds the sky, the sea and the land. It reads
  the weather, so the waves follow the wind and the sky darkens in a storm.

Each of them is meant to offer the same small set of sync tools:

| Tool | What it's for |
| --- | --- |
| **A seed and a clock** | Makes the weather deterministic: same seed + same time = same result, on every machine. |
| **Get a snapshot** | Packs the current state into a small bundle of numbers. The server uses this to make keyframes. |
| **Apply a snapshot** | Takes such a bundle and aims the weather at it. Clients use this on every keyframe. |
| **Interpolation** | When you apply a snapshot, the weather doesn't jump. It blends over a short time (a second or two) so the wind eases from one value to the next. |

The snapshot is **compact on purpose**: a handful of numbers, quantized (for
example, wind speed as one byte in tenths of a metre per second). A keyframe
every few seconds adds up to far less than a typical voice chat.

## The networked object *(planned)*

Making it work across Astron is the other half. We're adding it to the fork's
`direct` package, so you won't have to write it. It will be a
`DistributedEnvironment` object (and `DistributedEnvironmentAI` for the
server's side), with the client part written in C++ and hooked into Python.

In short, the object will carry:

| What | Kind of field | Notes |
| --- | --- | --- |
| Seed | `required` | Never changes while the object exists. |
| Clock (time and speed) | `required` | Includes the server's time stamp, see below. |
| Keyframe (the snapshot) | `required broadcast ram` | The latest one is kept by the State Server so latecomers get it on entry. |

You won't have to write this object yourself: it ships with the fork. When it
lands, this page and [examples/environment](../examples/environment) will show the
exact names and how to include it in your `.dc`.

What the short version is expected to look like for a game developer *(planned,
names may change)*:

```python
# On the AI (the server)
env = DistributedEnvironmentAI(air)
env.setSeed(12345)
env.generateWithRequired(zone)

# On the client: nothing special. When the object enters your interest, it
# starts driving the environment you registered:
environment.register(render, base.cam)     # your scene and camera
```

That is the idea we're holding ourselves to: **the less code you write, the
better.** The AI makes one object. The client registers its scene once.

## How a late joiner catches up

```mermaid
sequenceDiagram
    participant P as New player
    participant CA as Client Agent
    participant SS as State Server
    participant AI as AI

    AI->>SS: environment object (seed, clock, keyframe)
    Note over SS: keeps the current values
    P->>CA: interest in the zone (opened by the login service)
    CA->>SS: what is in this zone?
    SS-->>CA: environment object, with its newest values
    CA-->>P: CLIENT_ENTER_OBJECT_REQUIRED<br/>(seed, clock, keyframe)
    Note over P: starts the clock, applies the keyframe
    loop every few seconds
        AI->>SS: new keyframe
        SS-->>CA: update
        CA-->>P: CLIENT_OBJECT_SET_FIELD (keyframe)
        Note over P: eases towards it
    end
```

Because the keyframe is a normal `required` / `ram` field, there is nothing
special for late joiners: Astron already does it, as part of any object entering
a zone. (See [Interests, zones and objects showing up](handshake.md#interests-zones-and-objects-showing-up).)

## Keeping the clocks together

Deterministic weather needs everyone to agree on "now". The server's clock is the
boss, and each client estimates how far its own clock is from it.

Panda already has tools for this. `globalClockDelta`
(`direct.distributed.ClockDelta`) turns a local time into a 32-bit network
time stamp and back, and `TimeManager` measures the round-trip and the
offset. The environment's clock field uses those same network time stamps.

Practical advice:

* Use the **server's** time as the weather's time. Don't use anyone's wall clock.
* Re-measure the offset now and then (every minute or two), because clocks
  drift.
* If the offset changes by a lot, ease to the new time rather than jumping.
* If the game is paused on a client, the weather should keep following the
  server's clock when it resumes. That is the point of the clock being a field.

## How often to send keyframes

| Situation | Suggested |
| --- | --- |
| Calm weather, small changes | every 5 s |
| Storm building or fading | every 1–2 s |
| A gust or a lightning strike you want everyone to see together | send it as its own small event with a time stamp, and let each client play it at that time |

Cheaper still: send a keyframe only when something changed more than a small
amount. Fields that don't change cost nothing.

Lightning, thunder and other one-shot events are better as events than as state,
since there's no sense in "easing to" a lightning bolt. Make a small field with
the time stamp and the strike's seed.

## Doing it by hand today

You don't have to wait. The pattern needs only what's already in Panda and Astron.
Roughly:

1. In your `.dc`, make an object with `required` fields for the **seed** and the
   **start time**, and a `required broadcast ram` field for whatever
   changes (**wind, temperature**, whatever you track).
2. Have an AI create it in a zone everyone has an interest in.
3. On the client, run your own weather from the seed and the network time, and on
   every update of the changing field, blend your values towards the new ones.
4. Change only what has to be shared. Everything that can be worked out from the
   seed and the time, work out.

Our [hello example](../examples/hello-cluster) is the same shape with a single
text field.

## Sea and sky

* **Sea.** Waves already run on wind speed, so once the wind is synced the sea
  follows. The sea doesn't need its own network messages: it reads the same
  environment object. If you have **one big event that changes the sea** (a
  rogue wave, a whirlpool), make it a separate small event with a time stamp.
* **Sky.** Time of day is a clock, not a state, so it syncs the same way:
  the clock field above. Sun and moon positions come out of it.
* **Land.** Static land isn't networked. Anything that moves or changes (a
  tree falling, a door) should be a normal distributed object.

## What can still change

Names, the exact fields in the snapshot, and how many bytes a keyframe takes.
The shape (seed, clock, keyframes, local interpolation, AI as the owner) is the
part we're confident about.
