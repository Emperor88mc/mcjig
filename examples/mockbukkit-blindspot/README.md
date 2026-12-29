# The blind spot, reproduced

A plugin that passes its MockBukkit test and fails on a real server. Same plugin, same command, same
assertion — two harnesses, two answers.

```
mockbukkit   Tests run: 1, Failures: 0, Errors: 0     PASS
real server  blindspot: block=GOLD_BLOCK finished=false   FAIL
```

## The bug

`BlindspotPlugin` does its work on a thread it owns — the shape every "load it off the main thread"
plugin takes:

```java
Thread worker = new Thread(() -> {
    block().setType(Material.GOLD_BLOCK);   // world access, off-thread
    finished = true;                        // never reached on a real server
});
```

On Paper, the write gets far enough to set the block state, then the engine's `onPlace` hook runs
`AsyncCatcher` and throws:

```
Thread blindspot-worker failed main thread check: block onPlace
java.lang.IllegalStateException: Asynchronous block onPlace!
```

The worker thread dies on that line, so `finished = true` never executes. The world ends up
half-applied — block changed, plugin state unchanged — which is exactly the kind of state a restart
cannot repair, because the plugin now disagrees with its own world.

MockBukkit runs the same `setType` against a `WorldMock`: no thread guard, no engine hook, no
failure. The test goes green and the bug ships.

## Run the green half

```
mvn test
```

## Run the red half

From this example directory in the repository, install the local checkout. Run
the script only if you accept the [Minecraft EULA](https://aka.ms/MinecraftEULA).
It starts Paper with EULA acceptance enabled.

```
mvn package
python -m pip install ../..
python real_server_check.py
```

The script boots Paper 1.21.11 through mcjig, deploys the jar, runs `/blindspot demo`, waits, then
asks the plugin to report itself. It exits 0 when the blind spot reproduces and 1 when it does not,
so CI fails if a future Paper or mcjig release quietly makes the worker survive.

## Two details worth knowing

**The chunk has to be pinned.** mcjig generates a flat world and spawn chunks are not kept loaded,
so the script runs `forceload add 0 0` first. Without it, the block write hits an unloaded chunk and
the result depends on whether something happened to load it.

**The block is reset first.** Writing the same block state twice is a no-op, and a no-op never
reaches the engine hook this demo depends on. `setblock 0 64 0 minecraft:air` makes a repeated run
behave like a first one.

## What this proves, and what it does not

It proves one thing precisely: a mock cannot see a bug that only exists in the real engine's
execution model. It does not prove mocks are useless — MockBukkit is the right tool for the pure
logic that never touches a live server, and this repo is not asking anyone to stop using it.

The complement is what `mcjig` is for: run the same assertion against the thing that actually
enforces the rule.