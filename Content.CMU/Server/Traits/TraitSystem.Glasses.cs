using Content.Shared.Inventory;
using Content.Shared.Storage;
using Content.Shared.Storage.EntitySystems;

namespace Content.Server.Traits;

public sealed partial class TraitSystem
{
    [Dependency] private InventorySystem _inventory = default!;
    [Dependency] private SharedStorageSystem _storage = default!;

    private void CMUGiveGlasses(EntityUid wearer, EntityUid glasses)
    {
        foreach (var slot in new[] { "eyes", "pocket1", "pocket2" })
        {
            if (!_inventory.TryGetSlotEntity(wearer, slot, out _) &&
                _inventory.TryEquip(wearer, glasses, slot, silent: true, force: true))
                return;
        }

        if (_inventory.TryGetSlotEntity(wearer, "back", out var bag) && TryComp(bag, out StorageComponent? storage) &&
            _storage.Insert(bag.Value, glasses, out _, storageComp: storage, playSound: false))
            return;

        _sharedHandsSystem.PickupOrDrop(wearer, glasses, checkActionBlocker: false);
    }
}
