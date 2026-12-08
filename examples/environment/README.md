# Environment: weather, sea and sky over the network

**Coming soon.** The networked environment classes (`DistributedEnvironment` and
`DistributedEnvironmentAI`) are being built into the Panda3D fork's `direct`
package, so this repo doesn't define its own. When they land, this folder will
hold a short, runnable example of using them.

Until then, read [docs/syncing-the-world.md](../../docs/syncing-the-world.md) for
how it will work, and use the [hello cluster](../hello-cluster) to see the same
pattern (an AI-owned object whose field changes reach every player) running today.

The usage we're aiming for, **planned and subject to change**:

```python
# AI
env = DistributedEnvironmentAI(air)
env.setSeed(12345)
env.generateWithRequired(zone)

# Client
environment.register(render, base.cam)
```
