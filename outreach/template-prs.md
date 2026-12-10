# Item 1 — the two template PRs

Each is one new file, no edits to existing code. That is deliberate: a template maintainer will not
take a patch that rewrites their build, but will take a job they can delete in one keystroke.

Push them yourself — there is no token on this machine, so I cannot fork or open the PR.

---

## PR A — sVoxelDev/spigot-plugin-template (84 stars, already depends on MockBukkit)

The strongest possible target: its `build.gradle` already pulls `mockbukkit-v26.2` for tests. The PR
does not argue against the mock; it adds the one job the mock cannot do.

**File to add:** `.github/workflows/integration.yml`

```yaml
name: Integration (real server)

on:
  push:
    branches: ['**']
    tags-ignore: ['v*']
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  real-server:
    name: Boot the built plugin on a real Paper server
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: actions/setup-python@v5
        with:
          python-version: '3.13'

      - name: Build
        run: ./template build

      - name: Locate the plugin jar
        id: jar
        run: |
          jar=$(ls build/libs/*.jar | grep -v -e sources -e javadoc | head -n 1)
          echo "path=$jar" >> "$GITHUB_OUTPUT"
          echo "testing $jar"

      # The job this template is missing: the plugin is loaded by a real server, not a mock.
      # Boot time is ~15s warm, because the server jar is cached between runs.
      - uses: emperor88mc/mcjig@v1
        with:
          accept-eula: "true"      # you accept https://aka.ms/MinecraftEULA
          plugins: ${{ steps.jar.outputs.path }}
          command: |
            name=$(grep -m1 '^name:' src/main/resources/plugin.yml | awk '{print $2}')
            echo "waiting for [$name] to enable"
            for i in $(seq 1 30); do
              if grep -q "\[$name\]" .mcjig/server/logs/latest.log; then
                echo "ok: $name loaded on a real server"
                exit 0
              fi
              sleep 1
            done
            echo "the plugin never appeared in the server log"
            tail -n 50 .mcjig/server/logs/latest.log
            exit 1
```

**PR title:** `Add a real-server integration job`

**PR body:**

> The test suite runs against MockBukkit, which is the right default — it is fast and it covers the
> logic that never touches a live server.
>
> What it cannot cover is whether the shaded jar actually loads. A missing `plugin.yml` entry, an
> API version the server rejects, a shaded dependency that collides: all of those pass a mock and
> fail on boot. That is the failure a template's user hits first, and right now the template does
> not catch it.
>
> This adds one job that builds the jar, boots Paper 1.21.11 with it staged in `plugins/`, and
> asserts the plugin appears in the server log. It takes about 20 seconds warm (the 50 MB server jar
> is cached), needs no Docker, and is a single file you can delete if you disagree.
>
> I wrote mcjig. Disclosure aside, the job is deliberately dumb — a `grep` on the log rather than
> anything clever — so that it is obvious what it proves and what it does not.

---

## PR B — CrimsonWarpedcraft/plugin-template (77 stars, Paper + Java 25)

Same idea, adapted to their toolchain: Gradle KTS, Java 25, shaded jar, `./gradlew build`.

**File to add:** `.github/workflows/integration.yml`

```yaml
name: Integration (real server)

on:
  push:
    branches: ['main']
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  real-server:
    name: Boot the shaded jar on a real Paper server
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '25'

      - name: Build the shaded jar
        run: ./gradlew build -x test --stacktrace

      - name: Locate the shaded jar
        id: jar
        run: |
          jar=$(ls build/libs/*.jar | grep -v -e sources -e javadoc -e plain | head -n 1)
          echo "path=$jar" >> "$GITHUB_OUTPUT"
          echo "testing $jar"

      # paper-api here is 25.x/26.x, so pin the server the same way the build pins the API.
      # Bump this in the same commit that bumps `minecraft` in gradle/libs.versions.toml.
      - uses: emperor88mc/mcjig@v1
        with:
          accept-eula: "true"
          version: '1.21.11'
          java-version: '25'
          plugins: ${{ steps.jar.outputs.path }}
          command: |
            name=$(grep -m1 '^name:' src/main/resources/plugin.yml | awk '{print $2}')
            for i in $(seq 1 30); do
              if grep -q "\[$name\]" .mcjig/server/logs/latest.log; then
                echo "ok: $name loaded on a real server"
                exit 0
              fi
              sleep 1
            done
            tail -n 50 .mcjig/server/logs/latest.log
            exit 1
```

**PR title:** `Add a real-server boot check for the shaded jar`

**PR body:**

> `run-paper` makes a real server easy to start by hand, but nothing in CI asserts that the shaded
> jar loads. Shadow relocations and `plugin.yml` drift both fail at boot, not in unit tests, and the
> person who finds out is whoever downloads the release.
>
> This job builds the shaded jar, stages it into `plugins/` on a real Paper server, and greps the
> log for the plugin name. It is one file, deletes cleanly, and costs about 20s warm because the
> server jar is cached.
>
> Note the `version:` pin: it should move in the same commit as `minecraft` in
> `gradle/libs.versions.toml`, otherwise the job tests a server the template does not target.
>
> I wrote mcjig — see `examples/mockbukkit-blindspot` in that repo for an honest demo of where mocks
> are blind, since that is the argument this PR is making.

---

## Push recipe (either repo)

```
# 1. Fork in the browser, then:
git clone https://github.com/emperor88mc/spigot-plugin-template.git
cd spigot-plugin-template
git checkout -b ci/real-server-check

# 2. create .github/workflows/integration.yml with the block above
git add .github/workflows/integration.yml
git commit -m "Add a real-server integration job"
git push -u origin ci/real-server-check

# 3. open the PR with the title and body above
```

Two rules that decide whether these land:

- **Do not touch their build.** A maintainer who has to review a `build.gradle` change will close it.
- **Answer the first review comment within a day.** Both maintainers are solo; a slow PR is a dead PR.