using Content.Shared.Hands;
using Content.Shared.Weapons.Ranged.Components;

namespace Content.Shared.Weapons.Ranged.Systems;

public abstract partial class SharedGunSystem
{
    private void InitializeRuMCBurst()
    {
        SubscribeLocalEvent<GunComponent, GotUnequippedHandEvent>(OnRuMCGunUnequippedHand);
    }

    /// <summary>Stops an unfinished burst when the gun leaves the hands.</summary>
    private void OnRuMCGunUnequippedHand(Entity<GunComponent> ent, ref GotUnequippedHandEvent args)
    {
        if (Timing.ApplyingState || !ent.Comp.BurstActivated)
            return;

        ent.Comp.BurstActivated = false;
        ent.Comp.BurstShotsCount = 0;
        ent.Comp.ShootCoordinates = null;
        ent.Comp.Target = null;
        // Keep the recovery delay
        ent.Comp.NextFire += TimeSpan.FromSeconds(ent.Comp.BurstCooldown);

        DirtyField(ent.AsNullable(), nameof(GunComponent.BurstActivated));
        DirtyField(ent.AsNullable(), nameof(GunComponent.BurstShotsCount));
        DirtyField(ent.AsNullable(), nameof(GunComponent.NextFire));
    }
}
