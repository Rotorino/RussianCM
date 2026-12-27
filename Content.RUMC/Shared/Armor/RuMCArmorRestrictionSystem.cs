using Content.Shared._RMC14.Armor;
using Content.Shared.Inventory.Events;

namespace Content.Shared._RuMC14.Armor;

public sealed class RuMCArmorRestrictionSystem : EntitySystem
{
    public override void Initialize()
    {
        base.Initialize();

        SubscribeLocalEvent<RuMCArmorRestrictionComponent, IsEquippingTargetAttemptEvent>(OnEquipAttempt);
    }

    private void OnEquipAttempt(Entity<RuMCArmorRestrictionComponent> ent, ref IsEquippingTargetAttemptEvent args)
    {
        if (!HasComp<CMArmorComponent>(args.Equipment) && !HasComp<CMHardArmorComponent>(args.Equipment))
            return;

        if (Prototype(args.Equipment) is { } prototype && ent.Comp.AllowedEquipment.Contains(prototype.ID))
            return;

        args.Cancel();
    }
}
