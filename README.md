# Lab equipment booking with two MCP services

An inventory agent picks an instrument from a natural-language request. It asks
the inventory service to hold the requested quantity and passes the ticket and
pickup preference to a scheduling agent. The second agent selects a time and
books it through a different MCP server. The first agent confirms the hold only
after a matching booking reply. A busy slot or failed scheduling decision
releases the hold.

## Run the MCP example

Use Python 3.12 from this directory. The two servers use the official Python MCP
SDK. The client starts and stops both processes over stdio, with no ports to open.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py --fixture
python -m unittest discover -s tests -v
```

The fixture selects scope and 15:00 without a language model. It exercises both
real MCP processes on any supported Python host. On Windows activate the
environment with `.venv\Scripts\Activate.ps1`.

## Run the agents with a local language model

Tested on Apple silicon, macOS 26 with Apple Intelligence active, its on-device
model available, and Swift 6.2.3. Keep the same Python environment active.

```sh
swiftc model.swift -o lab-model
python demo.py
python demo.py --task 'Measure resistance using a multimeter' --preference 'In the morning'
python demo.py --count 2
```

Each decision uses a new Apple Foundation Models session with an enumerated
output schema. The inventory agent chooses scope or meter. The pickup agent
chooses 09:00 or 15:00. No API credentials are required. The model can make
semantic mistakes. Only the two instruments and two pickup slots are supported.
Outside this range the model still chooses a listed option. There is no silent
fallback to the fixture. The three recorded runs are in [evidence](evidence/).

## Message path

`InventoryAgent -> Proxy.reserve -> inventory.hold -> Handoff -> PickupAgent`
`PickupAgent -> Proxy.schedule -> pickup.book -> reply -> InventoryAgent -> Proxy.close -> inventory.finish`

* [bus.py](bus.py) maps public actions to endpoint names and tool schemas.
  It initializes MCP, discovers tools, validates and translates requests, applies
  a 10-second call timeout, checks responses and logs the sequence. See the
  [Cursor design note](evidence/cursor.md) for the reply mediator.
* [inventory.py](inventory.py) starts with one scope and two meters.
  [pickup.py](pickup.py) has one booking per slot. State lasts for a single
  MCP session. Duplicate releases cannot increase stock.
* [agents.py](agents.py) defines the two agents. They exchange a typed message
  and a reply in the client process. MCP connects the client to the tools.
* The Python proxy is an educational subset of [Apache Synapse](https://synapse.apache.org/userguide/config.html).
  It has no durable transaction log. A lost response after a successful booking
  could leave an orphaned slot. Production use would require reconciliation,
  authentication, persistent state and idempotent retries.

## Independent WSO2 Micro Integrator exercise

Download the [4.4.0 distribution](https://github.com/wso2/product-integrator-mi/releases/tag/v4.4.0)
and unpack it in a temporary directory. Set JAVA_HOME to a JDK 17 installation.
In the following commands MI_HOME is the absolute directory containing bin and
repository. Use a fresh local installation on a trusted network. The defaults
listen on all interfaces. Stop the runtime with Ctrl+C after testing.

```sh
export MI_HOME=/absolute/path/to/wso2mi-4.4.0
API="$MI_HOME/repository/deployment/server/synapse-configs/default/api"
mkdir -p "$API"
cp wso2/LabAPI.xml "$API/"
sh "$MI_HOME/bin/micro-integrator.sh"
```

In a second terminal at the project root, run `sh wso2/check.sh`. Compare with
[the actual HTTP responses](evidence/wso2.txt). The API normalizes a JSON
request and returns a route label, or HTTP 400 for an unsupported item.
The Python demo runs separately and does not require the Java runtime.

## Reading

* [WSO2 ESB](https://wso2.com/products/enterprise-Service-Bus/),
  [MI documentation](https://mi.docs.wso2.com/en/4.4.0/),
  [integration patterns, historical PDF](https://wso2.com/wso2_resources/wso2-whitepaper-enterprise-integration-patterns-with-wso2-esb.pdf)
* [Apache Synapse](https://synapse.apache.org/),
  [clustering, historical PDF](https://wso2.com/files/esb_clustering_guide.pdf)
* [Mule runtime](https://docs.mulesoft.com/on-premises/latest/),
  [architecture overview in EMPOWER, PDF p. 82](https://www.empower-fp7.eu/wp-content/uploads/D311b_EMPOWER_Technologies-and-Architectures_final_V20.pdf#page=82)
* [MCP reference servers](https://github.com/modelcontextprotocol/servers)
  and [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
