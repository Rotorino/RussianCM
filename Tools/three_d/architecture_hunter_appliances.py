"""Rebuild the Hunter appliance and display surveys even after queue reclassification."""
import json

from architecture_colmartech_inventory import survey
from architecture_hunter_gallery_inventory import GENERATED


def main():
    inventory=json.loads((GENERATED/'architecture-ship-assembly-queue.json').read_bytes())
    refs={i for group in inventory['placements'].values() for p,u,i in group}
    for family,sprite,count,stems in [
        ('remaining','CMU14/',10,('CMPaperBinPaperBin1','CryoPodPredCell','BaseMachinePoweredSouthOffset15x15')),
        ('trays','/machinery/hydroponics.rsi',9,('CMHydroponicsTrayYautjaTray',)),
        ('spikes','/machinery/kitchen.rsi',6,('KitchenSpikeSpike',)),
        ('bedrolls','/obj/structures/rollerbed.rsi',6,('RollerBedSpawnFoldedBedroll',)),
        ('cold-storage','/32x32_hunter_props.rsi',4,('CMLockerFridgeClosedSouth',)),
        ('washroom','/watercloset.rsi',10,('BaseMachinePoweredShower','BaseStructureSinkEmptied')),
        ('coffins','/structures/closet.rsi',7,('ObjStructureClosetCoffinPredator',)),
        ('freight','/obj/structures/crates.rsi',21,('BaseStructureDensecrate','BaseStructureSecureCrateStrapped')),
        ('appliances','/machinery/yautja_machines.rsi',52,(
            'CMAutolatheAutolathe','CMChemMasterMixer0','CMDispenserBooze','CMDispenserSoda',
            'CMLockerFridgeClosed','CMLockerFridgeFridge1','CMMicrowaveLockedPoweredMw','CMOperatingTableTable2Idle',
            'CMVendorDinnerware','CMVendorNutri','CMVendorSeeds','RMCChemDispenserGroundDispenser',
            'RMCKitchenReagentGrinder','RMCPodDoorButtonDoorctrl','RecyclerGrinder','WaterTankFull','WeldingFuelTankFull')),
        ('bar-props','CMU14/HunterShip/obj/items/',50,('DrinkGlassGlassEmpty','BaseItemVialSouth')),
        ('place-settings','CMU14/HunterShip/obj/items/',65,(
            'FoodPlateTray','BaseItemTray','BaseItemPlate','ForkFork','SpoonSpoon',
            'FoodBreadMeatXeno','FoodPieXeno','KitchenKnifeKnife')),
    ]:
        prefixes=tuple('CMUHunterShipPlaced'+s for s in stems)
        if family=="remaining":
            prefixes+=("CMUHunterShipBookcaseBookRandomx",)
        if family=="freight":
            prefixes+=("CMUHunterShipObjStructureClosetCrateClosedBasicSouth","CMUHunterShipObjStructureClosetCrateSecureSecureLockedBasicSouth")
        survey(sprite,count,f'architecture-hunter-{family}.json',{r for r in refs if r.startswith(prefixes)})


if __name__=='__main__':
    main()
