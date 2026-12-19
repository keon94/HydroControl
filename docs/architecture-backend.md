# The backend, in diagrams

How a machine description becomes a running daemon, and how a change
travels through it. The words behind each box are in
[declarative-vendors.md](declarative-vendors.md) (config/ and vendors/) and
[DESIGN.md](DESIGN.md) §6 (the server and its services). The page is in
[architecture-ui.md](architecture-ui.md).

## The layers

Top to bottom: the clients ask the engine; the engine asks the machine
for a capability; `config/` says what the machine is; `vendors/` turns
both into reads and writes on the hardware. The engine imports only `vendors.protocols`, `vendors.loader` and
`vendors.models`: it never names a machine, a register or a driver.

```mermaid
flowchart TB
  clients["clients<br/>page · window · tray · CLI · bar widget"]

  subgraph engine["engine/ — machine-agnostic"]
    direction LR
    server["server/<br/>FastAPI on 127.0.0.1:8781"]
    services["services<br/>apply · presets · fans · power ·<br/>dock · profile-button · events"]
    storage["storage/<br/>SQLite: profile, dock, gate"]
    hardware["core/hardware.py<br/>desired vs actual, apply the diff"]
    machine["core/machine.py<br/>get() · supports(capability)"]
    server --> services --> hardware --> machine
    services <--> storage
  end

  subgraph config["config/ — declarative, no code"]
    direction LR
    schema["schema/<br/>core · chassis/* · brands/*<br/>(JSON Schema)"]
    chassisY["chassis/&lt;chassis&gt;.yaml<br/>EC access, identity,<br/>kernel driver"]
    brandY["brands/&lt;brand&gt;/&lt;family&gt;.yaml<br/>variants: DMI match, firmware versions,<br/>named registers, modes, limits,<br/>peripherals, dock, UI labels"]
    schema -. validates .-> chassisY & brandY
  end

  subgraph vendors["vendors/ — imperative, per machine"]
    direction LR
    protocols["protocols.py<br/>MachineProtocol · DriverAdapter ·<br/>LightbarAdapter · DockAdapter"]
    loader["loader.detect()<br/>validate, match DMI + silicon,<br/>merge firmware patches"]
    variant["variant class<br/>@variant('brand/family/model-…')"]
    subgraph shared["composed, not inherited"]
      direction LR
      chassisPy["chassis/&lt;chassis&gt;/<br/>EC transport, driver adapter,<br/>fan tables, GPU mode, …"]
      generic["generic/<br/>uefi · ryzen_smu · cpufreq · tcc"]
      components["components/<br/>lightbar controllers"]
      dockPy["brands/&lt;brand&gt;/&lt;dock&gt;.py<br/>DockAdapter (frames)"]
    end
    loader -- builds --> variant
    variant -. implements .-> protocols
    variant --> chassisPy & generic
  end

  subgraph hw["the machine"]
    direction LR
    ec["EC<br/>acpi_call / driver sysfs"]
    kernel["kernel driver<br/>stock + patches/ via DKMS"]
    efi["EFI variables"]
    smu["SMU · cpufreq"]
    usb["USB / hidraw<br/>keyboard, lightbar"]
    ble["Bluetooth LE<br/>cooling dock"]
  end

  clients <--> server
  machine -- "detect() once" --> loader
  machine -. "capabilities, by name" .-> protocols
  chassisY & brandY --> loader
  chassisPy --> ec & kernel
  generic --> efi & smu
  components --> usb
  dockPy --> ble
```

## Identifying the machine

Once per boot, on the first `machine.get()`. Anything short of one clean
match leaves the machine unidentified, and then nothing is written.

```mermaid
sequenceDiagram
  autonumber
  participant E as engine/core/machine
  participant L as vendors/loader
  participant C as config/
  participant S as config/schema/
  participant V as variant class

  E->>L: detect()
  L->>C: read chassis + brand files
  L->>S: validate each file
  alt a file fails its schema, or two variants could fit one machine
    L-->>E: unidentified (why: every problem found)
  end
  L->>L: match DMI, then CPU and GPU silicon, against each variant
  alt no match, or the variant is refused
    L-->>E: unidentified (why)
  end
  L->>L: pick the firmware section and patches for this EC / BIOS version
  L->>V: build it with the merged data
  V-->>L: the machine (CAPABILITIES, peripherals)
  L-->>E: Detected
  E->>E: keep it for the life of the process
```

## A change, end to end

A POST from any client. The route is thin: the service does the work, so
the profile button, an event (power source, cooling, resume) and a request
change the machine the same way.

```mermaid
sequenceDiagram
  autonumber
  participant P as client
  participant R as route (routing.py)
  participant G as guard.py
  participant Sv as service
  participant St as storage
  participant M as machine (variant)
  participant H as EC / driver / EFI
  participant B as broadcast.py

  P->>R: POST /api/… (X-OpenChassis-Token)
  R->>G: Host + Origin, token, firmware gate
  alt refused
    G-->>P: 403 (Host, Origin, token) or 423 (firmware gate held)
  end
  R->>Sv: the request, typed (pydantic)
  Sv->>St: keep the new setting (one transaction)
  Sv->>M: e.g. apply_mode("…"), by capability
  M->>H: write the named register's value
  M->>H: read it back / wait for the firmware's record
  alt the firmware didn't take it
    M-->>Sv: MachineError naming what was read
    Sv-->>P: 500 naming the error (traceback in the journal)
  end
  Sv-->>R: done
  R-->>P: 200
  R->>B: changed: [the router's tag]
  B-->>P: event on /api/events (every open client)
```

## The services in the one process

`openchassis-server` starts these in order and stops them in reverse
(`engine/core/services.py`); one that fails is logged and reported at
`GET /api/services`, and the others run.

```mermaid
flowchart TB
  main["server/main.py<br/>bind the port first, then build"] --> daemon["Daemon (server/daemon.py)<br/>hardware · profile store · gate · services"]
  daemon --> apply["apply<br/>saved settings in, once a boot and on resume"]
  daemon --> tokens["tokens<br/>the app's API token"]
  daemon --> button["profile-button<br/>the keyboard's profile key"]
  daemon --> locks["lock-keys"]
  daemon --> presets["presets<br/>follow cooling and power source"]
  daemon --> power["power<br/>Power Saver, lighting on battery"]
  daemon --> dock["dock<br/>BLE link on its own thread and loop"]
  daemon --> events["events<br/>kernel uevents, logind wake-ups"]
  events -. "start, resume, uevents" .-> apply & power
  daemon --> app["FastAPI app<br/>routes/ · guard · /api/events · /api/logs/stream"]
```
