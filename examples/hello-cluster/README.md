# Hello cluster

The smallest game that uses every part: a client connects, says hello, logs in
through an UberDOG, and watches a sign that the AI changes every two seconds.

| File | What it is |
| --- | --- |
| `hello.dc` | The three object types: `LoginManager`, `DistributedWorld`, `DistributedSign`. |
| `astrond.yml` | The server config (MongoDB). |
| `ud.py` | The UberDOG: runs the login service. |
| `ai.py` | The AI: makes the world and the sign, changes the sign. |
| `client.py` | A player. |
| `hello/net.py` | The three small things Panda needs: the hello our Astron expects, passing field updates to your objects on the server, and ignoring "interest is open". |
| `hello/*.py` | One file per object side: `X` (client), `XAI` (AI), `XUD` (UberDOG). |
| `smoke-test.sh` | Starts everything on spare ports, runs a client, cleans up. |

Run it (each in its own terminal, in this folder, with MongoDB running):

```
astrond astrond.yml
python ud.py
python ai.py
python client.py [host] [port] [name]
```

or all at once with `ASTROND=/path/to/astrond ./smoke-test.sh`.

## Things worth noticing

* **`hello.dc`** starts with `from hello.X/AI import X/AI` lines. Panda reads
  them to find your Python classes: the plain name for clients, `/AI` for AIs,
  `/UD` for UberDOGs.
* **The world object** (`DistributedWorld`) has no fields. It exists because
  an interest asks the *parent* object what is in a zone. No parent, no answer.
* **`LoginManagerUD.login`** is where you would check a password. After deciding
  yes, it does three things: answers the client, moves the client to ESTABLISHED
  (`setClientState`), and opens an interest for it (`clientAddInterest`).
* **The client never opens its own interest**: `add_interest: disabled`.
* You will see two harmless warnings from Panda on the client, "parent 1000 not
  present" (the client doesn't hold the world object itself, only what's in its
  zone) and "handle not found: 1" (Panda doesn't know about interests a
  server opened).
