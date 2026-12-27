"""Match Charon grates to visible Hybrisa support on the same grid."""
def fit_walkways(instances, records):
    def anchor(e):
        transform = records[e["id"]]["components"]["Transform"]
        return transform.get("parent"), tuple(e["position"]), e.get("elevation", 0)

    supports = {anchor(e) for e in instances
                if e.get("modelId") == "CMU3DHybrisaLatticeCatwalk"
                and e.get("prototype") == "RMCCatwalkHybrisaLattice"}
    if not supports:
        return
    for e in instances:
        if (e.get("modelId") == "CMU3DPlanetCharonLavaCatwalkAlt"
                and e.get("prototype") == "CMUCharonsCrucibleLavaCatwalkAlt"
                and anchor(e) in supports):
            x, y, z = e.get("renderOffset", (0, 0, 0))
            e["renderOffset"] = [x, y, z + .028]
