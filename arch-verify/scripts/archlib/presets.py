"""Architecture style presets. A preset says which layers exist and which layer may depend on which.

`allowed[layer]` lists layers it MAY depend on (itself is always allowed).
`None` means unrestricted (e.g. the composition root / bootstrap layer).
Everything not allowed becomes a generated `must not depend on` rule, so a new layer
automatically gets the full set of guards.
"""

HEXAGONAL = {
    "layers": ["domain", "ports", "application", "adapters_in", "adapters_out", "adapters", "bootstrap"],
    "allowed": {
        "domain": [],
        "ports": ["domain"],
        "application": ["domain", "ports"],
        "adapters_in": ["domain", "ports", "application"],   # driving adapters call use cases
        "adapters_out": ["domain", "ports"],                  # driven adapters implement ports
        "adapters": ["domain", "ports", "application"],       # un-split adapter folder (lenient)
        "bootstrap": None,                                    # composition root wires everything
    },
    "description": "Ports & adapters: domain is the core, everything points inward.",
}

PRESETS = {"hexagonal": HEXAGONAL}
