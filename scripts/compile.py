"""Recompile contracts/AgentAttestationRegistry.sol into the JSON
artifact at contracts/AgentAttestationRegistry.json.

Pinned to solc 0.8.24 + optimizer enabled (200 runs). Re-run this only
if the .sol changes; the committed JSON is the deploy source of truth."""

from __future__ import annotations

import json
from pathlib import Path

from solcx import compile_source, install_solc, set_solc_version


SOLC_VERSION = "0.8.24"
HERE = Path(__file__).parent.parent
SRC = HERE / "contracts" / "AgentAttestationRegistry.sol"
OUT = HERE / "contracts" / "AgentAttestationRegistry.json"


def main() -> None:
    install_solc(SOLC_VERSION)
    set_solc_version(SOLC_VERSION)
    source = SRC.read_text()
    compiled = compile_source(
        source,
        output_values=["abi", "bin", "bin-runtime"],
        solc_version=SOLC_VERSION,
        optimize=True,
        optimize_runs=200,
    )
    key = next(k for k in compiled if "AgentAttestationRegistry" in k)
    art = compiled[key]
    OUT.write_text(json.dumps(
        {
            "abi": art["abi"],
            "bytecode": "0x" + art["bin"],
            "deployedBytecode": "0x" + art["bin-runtime"],
            "compiler": f"solc-{SOLC_VERSION}",
            "optimizer": True,
            "optimize_runs": 200,
        },
        indent=2,
    ))
    print(f"wrote {OUT} ({len(art['bin']):,} chars of bytecode)")


if __name__ == "__main__":
    main()
