"""All remaining Mohawk prototypes, including the repeated deployment ships."""
import json
from architecture_colmartech_inventory import survey
from architecture_hunter_gallery_inventory import GENERATED


def main():
    inventory=json.loads((GENERATED/'architecture-ship-assembly-queue.json').read_bytes())
    refs={ref for group,sites in inventory['placements'].items() for _,_,ref in sites
          if ref.startswith('CMUMohawk') and not group.startswith('Lower ramp control case draft')}
    survey('.rsi',122,'architecture-mohawk-assemblies.json',refs)


if __name__=='__main__':
    main()
