# C++ examples

**Placeholder.** A C++ distributed-object framework (the `.dc` parsing,
the client agent connection, and the AI/UberDOG side) is being built and tested
against this same Astron. When it is ready it will move into this repo, and
this folder will hold:

* `hello-cluster/`: the same hello cluster as the Python example, in C++
  (login through an UberDOG, a sign that the server changes).
* A short walk-through of the handshake in C++, matching
  [docs/handshake.md](../../docs/handshake.md).

Meanwhile, [docs/handshake.md](../../docs/handshake.md) has every byte you need
to write a client yourself. Panda's C++ `.dc` parser and packer (`DCFile`,
`DCPacker`) work as they are: only the object layer on top of them is Python.
