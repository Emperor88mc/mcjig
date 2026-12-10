# Writing a provider adapter

This is the highest-leverage contribution to mcjig, and it is deliberately small: one
file, no changes to the harness, about 120 lines including docstrings.

If you get stuck, open a draft PR early — partial adapters are welcome, and someone will
help you finish it.

## What a provider has to answer

```python
class Provider(ABC):
    id: str        # "paper", "fabric", "folia"
    label: str     # "Paper" — shown in errors
    experimental: bool = False

    def list_versions(self) -> list[str]:
        """Version strings, newest first."""

    def resolve(self, version: str | None = None, *, allow_alpha: bool = False) -> Build:
        """Pick one concrete build, or raise."""

    def required_java(self, version: str) -> int | None:
        """Minimum JVM major version, if you can determine it."""
```

`Build` carries what the harness needs to provision:

```python
Build(
    provider="paper",
    version="1.21.11",
    build="132",                    # build id, shown to users
    channel="STABLE",               # STABLE | BETA | ALPHA | LOCAL
    released="2026-05-11T11:43:09Z",
    artifact=Artifact(
        name="paper-1.21.11-132.jar",   # filename on disk
        url="https://...",              # https URL to download
        size=54846016,
        sha256="5ffef465...",           # REQUIRED if the provider publishes one
        local_path=None,                # set INSTEAD of url if already on disk
    ),
)
```

## Rules

1. **Always carry a digest if the source publishes one.** `Cache.fetch` refuses
   unverified artifacts, so without a digest your adapter cannot work.
2. **Never fabricate a `Build`.** If you cannot find a build, raise `ProviderError` with
   what you looked for. A fake build produces an incomprehensible failure later.
3. **Respect the channel gate.** If the newest version only has ALPHA builds and the
   caller did not pass `allow_alpha`, either raise `ChannelNotAllowed` (when a version
   was explicitly requested) or continue scanning older versions (when it was not).
4. **Use `get_json`, not `urllib` directly.** It applies the retry policy that keeps CI
   from failing on a single CDN blip.
5. **Give real numbers in `required_java`.** If you cannot determine it, return `None` —
   do not guess, or you will block valid runs.

## Walkthrough: adding Fabric

Fabric gives us a loader version and an installer, not a ready-made server jar, so the
adapter has work to do.

### 1. Find the endpoints

```bash
curl https://meta.fabricmc.net/v2/versions/loader/1.21.11
curl https://meta.fabricmc.net/v2/versions/installer
```

The loader endpoint returns a list newest-first; `[0].loader.version` is the newest
loader for that game version.

### 2. Write the adapter

```python
# src/mcjig/providers_fabric.py  (or inline in providers.py to start)
class FabricProvider(Provider):
    id = "fabric"
    label = "Fabric"
    experimental = True

    BASE = "https://meta.fabricmc.net/v2"

    def list_versions(self) -> list[str]:
        data = get_json(f"{self.BASE}/versions/game")
        return [v["version"] for v in data if v.get("stable")]

    def resolve(self, version: str | None = None, *, allow_alpha: bool = False) -> Build:
        version = version or self.list_versions()[0]
        loaders = get_json(f"{self.BASE}/versions/loader/{version}")
        if not loaders:
            raise ProviderError(f"fabric has no loader for {version}")
        loader = loaders[0]["loader"]["version"]
        installer = loaders[0]["installer"]["version"]
        return Build(
            provider=self.id,
            version=version,
            build=f"{loader}+{installer}",
            channel="STABLE",
            artifact=Artifact(
                name=f"fabric-server-{version}.jar",
                url=(
                    "https://meta.fabricmc.net/v2/versions/loader/"
                    f"{version}/{loader}/{installer}/server/jar"
                ),
                size=None,
                sha256=None,
            ),
        )
```

### 3. Deal with the missing digest

Fabric's server-jar endpoint does not publish a checksum, and `Cache.fetch` will refuse
it. Two honest options:

- Compute and pin a digest per release in a checked-in `fabric.json`, and fail the
  adapter for versions not yet pinned. Slow to keep current, but verifiable.
- Add an explicit `Artifact.unverified_reason` field and require the caller to opt in
  with `--allow-unverified`, printing a warning. This keeps the safe default and makes
  the risk a decision rather than an accident.

Pick one and say why in the PR. Both are defensible; silently skipping verification is
not.

### 4. Register it

```python
PROVIDERS: dict[str, type[Provider]] = {
    PaperProvider.id: PaperProvider,
    VanillaProvider.id: VanillaProvider,
    FabricProvider.id: FabricProvider,
}
```

### 5. Test it without the network

Every provider test in `tests/test_providers.py` monkeypatches `providers.get_json` and
serves a fixture from `tests/fixtures/`. Capture one real response, commit it, and assert
on the `Build` your adapter produces from it. Tests must pass with the network off.

```python
def test_fabric_resolves_a_loader(monkeypatch, fabric_routes):
    install(monkeypatch, fabric_routes)
    build = providers.FabricProvider().resolve("1.21.11")
    assert build.channel == "STABLE"
    assert "+" in build.build
```

### 6. Prove it boots

A unit test on the JSON is necessary but not sufficient. Before you open the PR:

```bash
mcjig run --provider fabric --version 1.21.11 --accept-eula -- echo ok
```

Paste the real output in the PR description. If it does not boot, say so and open the PR
as a draft — a half-working adapter that is honest about it is more useful than silence.

## Checklist

- [ ] `list_versions()` is newest-first and survives a weird tag (see the
      `nightly-build` test in `tests/test_providers.py`)
- [ ] `resolve(None)` never returns an ALPHA build
- [ ] `resolve("x")` on an ALPHA-only version raises `ChannelNotAllowed`
- [ ] Every `Artifact` has a digest, or the PR explains why not
- [ ] `required_java` returns a real number or `None`
- [ ] Fixtures committed; tests pass offline
- [ ] `mcjig run --provider <yours> --accept-eula -- echo ok` output pasted in the PR
- [ ] Row added to the provider table in `README.md`
